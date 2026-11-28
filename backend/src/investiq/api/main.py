import logging
import json
import re
import asyncio
import unicodedata
from contextlib import asynccontextmanager
from time import perf_counter

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import StreamingResponse
from langchain.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage
from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver

from investiq.agent.agent import DB_URI, get_agent, get_llm
from investiq.agent.quote_evidence_guard import missing_quote_evidence_response
from investiq.api.schemas import ChatRequest, ChatResponse

logger = logging.getLogger("uvicorn.error").getChild(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Opening Postgres checkpointer")
    async with AsyncPostgresSaver.from_conn_string(DB_URI) as checkpointer:
        await checkpointer.setup()
        logger.info("Postgres checkpointer initialized")
        app.state.agent = get_agent(checkpointer=checkpointer)
        yield
    logger.info("Postgres checkpointer closed")


app = FastAPI(lifespan=lifespan)


@app.get("/")
async def root():
    return {"message": "Hello World"}


class _VisibleTextFilter:
    """Remove reasoning tags even when they span model chunks."""

    def __init__(self):
        self.pending = ""
        self.thinking = False

    def feed(self, text: str) -> str:
        self.pending += text
        visible = []
        while self.pending:
            tag = "</think>" if self.thinking else "<think>"
            position = self.pending.lower().find(tag)
            if position >= 0:
                if not self.thinking:
                    visible.append(self.pending[:position])
                self.pending = self.pending[position + len(tag):]
                self.thinking = not self.thinking
                continue
            # Retain only a suffix that could be the beginning of a tag.
            keep = 0
            for length in range(1, min(len(self.pending), len(tag) - 1) + 1):
                if tag.startswith(self.pending[-length:].lower()):
                    keep = length
            if not self.thinking:
                visible.append(self.pending[:-keep] if keep else self.pending)
            self.pending = self.pending[-keep:] if keep else ""
            break
        return "".join(visible)

    def finish(self) -> str:
        text = "" if self.thinking else self.pending
        self.pending = ""
        return text


def _message_text(message: AIMessage) -> str:
    content = message.content
    if isinstance(content, list):
        return "".join(
            block.get("text", "") for block in content
            if isinstance(block, dict) and block.get("type") == "text"
            and isinstance(block.get("text"), str)
        )
    return content if isinstance(content, str) else ""


def _event(**data: str) -> str:
    return json.dumps(data, ensure_ascii=False) + "\n"


def _tool_evidence(results: list[ToolMessage]) -> list[str]:
    evidence = []
    for result in results:
        if result.status != "success":
            continue
        try:
            data = json.loads(result.content)
            if result.name in {"get_selic_rate", "get_cdi_rate", "get_ipca"} and "error" not in data:
                evidence.append(f'{data["indicator"]}: {data["value"]} {data["unit"]}; referência: {data["reference_date"]}; fonte: {data["source"]}; coleta: {data["fetched_at"]}. {data.get("warning", "")}')
            elif len(results) > 1 and result.name == "get_stock_quote":
                if data.get("status") == "success":
                    evidence.append(f'Cotação {data["ticker"]}: {data["price"]} {data["currency"]}; referência: {data["market_time"]}; coleta: {data["fetched_at"]}; fonte: {data["source"]}. {data["warning"]}')
                elif data.get("error"):
                    evidence.append(f'Cotação indisponível: {data["error"]}; fonte: {data["source"]}.')
            elif len(results) > 1 and result.name in {"simulate_cdb", "simulate_cdb_cdi"}:
                if data.get("error"):
                    evidence.append(f'Simulação indisponível: {data["error"]}.')
                else:
                    evidence.append(f'Simulação: {data["warning"]} Fonte: {data["source"]}; coleta: {data["fetched_at"]}.')
        except (ValueError, TypeError, KeyError, AttributeError):
            continue
    return list(dict.fromkeys(evidence))


def _check_corpus_references(answer: str, results: list[ToolMessage]) -> str:
    if not results or any(r.name != "search_investment_documents" for r in results):
        return answer
    citations = set()
    for result in results:
        if result.status != "success":
            continue
        try:
            citations.update(chunk["citation"] for chunk in json.loads(result.content).get("chunks", [])
                             if isinstance(chunk, dict) and isinstance(chunk.get("citation"), str))
        except (ValueError, TypeError, KeyError, AttributeError):
            continue
    lines = [line.strip().strip("*").strip() for line in answer.splitlines()]
    sources = [re.sub(r"^Fonte\s*[—–:-]\s*", "", line, flags=re.I).strip() for line in lines
               if re.match(r"^Fonte\s*[—–:-]", line, flags=re.I)]
    if not sources or any(source not in citations for source in sources):
        return "Não foi possível confirmar as referências da resposta na base. Tente reformular a pergunta."
    # Exact citation matching establishes provenance only, not semantic support.
    return answer


def _fgc_scope_answer(question: str, passages: list[dict[str, str]], fallback: str) -> str | None:
    """Return a corpus-only answer for broad FGC scope questions, or fallback if unsupported."""
    asks_fgc = re.search(r"\bFGC\b|Fundo Garantidor", question, re.I)
    challenges_scope = re.search(
        r"\b(qualquer|todo(?:s|as)?|sem\s+(?:nenhum\s+)?limite|sem\s+condi(?:ção|ções)|"
        r"independentemente\s+de)\b", question, re.I,
    )
    asks_limit = re.search(r"\b(limite|valor|montante|sem\s+limite)\b", question, re.I)
    asks_conditions = re.search(r"\b(condi(?:ção|ções)|qualquer|todo(?:s|as)?)\b", question, re.I)
    if not (asks_fgc and challenges_scope and (asks_limit or asks_conditions)):
        return None

    chosen: list[dict[str, str]] = []
    if asks_limit:
        limit_passages = [p for p in passages if
            re.search(r"\b(?:limite|teto)\b", p["text"], re.I)
            and re.search(r"\b(?:mil|milh(?:ão|ões))\b", p["text"], re.I)
            and re.search(r"\bCPF\b|\bCNPJ\b", p["text"], re.I)]
        if not limit_passages:
            return fallback
        chosen.extend(limit_passages)

    if asks_conditions:
        condition_passages = [p for p in passages if
            re.search(r"elegíveis?", p["text"], re.I)
            and re.search(r"associad[oa]s?", p["text"], re.I)
            and re.search(r"regulamento|eventos? previstos", p["text"], re.I)]
        # A universal claim also needs retrieved evidence that coverage is limited
        # to eligible products, or names products that are explicitly excluded.
        exclusions = [p for p in passages if
            re.search(r"(?:n(?:ão|ao)\s+s(?:ão|ao)\s+cobert[oa]s?|nem\s+todo|nem\s+todas)", p["text"], re.I)]
        if not condition_passages or not exclusions:
            return fallback
        chosen.extend(condition_passages)
        chosen.extend(exclusions)

    unique: list[dict[str, str]] = []
    seen = set()
    for passage in chosen:
        key = (passage["text"], passage["citation"])
        if key not in seen:
            seen.add(key)
            unique.append(passage)
    excerpts = "\n\n".join(f'> {p["text"]}' for p in unique)
    citations = dict.fromkeys(p["citation"] for p in unique)
    sources = "\n".join(f"Fonte — {citation}" for citation in citations)
    return f"{excerpts}\n\nFontes:\n{sources}"


def _diversification_coverage_answer(
    question: str, passages: list[dict[str, str]], fallback: str,
) -> str | None:
    """Answer compound diversification questions only when retrieved text covers both parts."""
    def fold(text: str) -> str:
        return "".join(char for char in unicodedata.normalize("NFD", text.lower())
                       if unicodedata.category(char) != "Mn")

    folded_question = fold(question)
    asks_definition = bool(re.search(r"\bdiversificac\w*\b", folded_question)) and bool(
        re.search(r"\bo que (?:e|significa)\b|\bsignific\w*\b|\bdefin\w*\b|"
                  r"\bconceito\b|\bexplique\b|\bdescreva\b", folded_question)
    )
    asks_uneliminated_risks = bool(
        re.search(r"\bnao elimin\w*\b", folded_question)
        or re.search(r"\bquais? riscos?\b.{0,60}\bdiversificac\w*\b", folded_question)
    )
    if not (asks_definition and asks_uneliminated_risks):
        return None

    chosen = []
    for passage in passages:
        text = passage["text"]
        folded = fold(text)
        describes_spreading = bool(
            re.search(r"\bdistribu\w* recursos\b", folded)
            or re.search(r"\bdiversific\w* entre\b", folded)
        )
        describes_concentration_reduction = bool(
            re.search(r"\breduz\w* a concentrac\w*\b", folded)
            or re.search(r"\breduz\w* concentrac\w*\b", folded)
        )
        names_uneliminated_risk = bool(
            re.search(r"\bsem elimin\w*\b", folded)
            and re.search(r"\b(perdas?|riscos?)\b", folded)
        )
        if ((describes_spreading and describes_concentration_reduction)
                or names_uneliminated_risk):
            chosen.append(passage)

    has_definition = any(
        (re.search(r"\bdistribu\w* recursos\b", fold(p["text"]))
         or re.search(r"\bdiversific\w* entre\b", fold(p["text"])))
        and (re.search(r"\breduz\w* a concentrac\w*\b", fold(p["text"]))
             or re.search(r"\breduz\w* concentrac\w*\b", fold(p["text"])))
        for p in chosen
    )
    has_risk_limit = any(
        re.search(r"\bsem elimin\w*\b", fold(p["text"]))
        and re.search(r"\b(perdas?|riscos?)\b", fold(p["text"]))
        for p in chosen
    )
    if not (has_definition and has_risk_limit):
        return fallback

    excerpts = "\n\n".join(f'> {p["text"]}' for p in chosen)
    citations = dict.fromkeys(p["citation"] for p in chosen)
    sources = "\n".join(f"Fonte — {citation}" for citation in citations)
    return f"{excerpts}\n\nFontes:\n{sources}"


async def _repair_corpus_references(answer: str, results: list[ToolMessage], question: str) -> str:
    if not results or any(result.name != "search_investment_documents" for result in results):
        return answer
    fallback = "Não foi possível confirmar trechos suficientes na base para responder. Tente reformular a pergunta."
    passages = []
    for result in results:
        try:
            if result.name == "search_investment_documents" and result.status == "success":
                for chunk in json.loads(result.content).get("chunks", []):
                    if isinstance(chunk, dict) and isinstance(chunk.get("content"), str) and isinstance(chunk.get("citation"), str):
                        for paragraph in re.split(r"\n\s*\n|\n(?=-\s)", chunk["content"]):
                            paragraph = " ".join(paragraph.split())
                            unwanted_fgc = (re.search(r"\bFGC\b|Fundo Garantidor", paragraph, re.I)
                                            and not re.search(r"\b(FGC|garantia|proteção|cobertura)\b", question, re.I))
                            if len(paragraph) >= 35 and not paragraph.startswith(("#", ">")) and not unwanted_fgc:
                                passages.append({"text": paragraph, "citation": chunk["citation"]})
        except (ValueError, TypeError, AttributeError):
            continue
    if not passages:
        return fallback
    fgc_scope_answer = _fgc_scope_answer(question, passages, fallback)
    if fgc_scope_answer is not None:
        return fgc_scope_answer
    diversification_answer = _diversification_coverage_answer(question, passages, fallback)
    if diversification_answer is not None:
        return diversification_answer
    try:
        messages = [
            SystemMessage(content=("Selecione somente os trechos que sustentam semanticamente a resposta à pergunta. "
                "Selecione todos os aspectos pedidos, inclusive definição e efeito quando existirem. "
                "Não escolha passagens que acrescentem assuntos não pedidos, nem que contradigam outras mais específicas. "
                "Não responda com suas palavras. Retorne apenas JSON com indices: uma lista de números inteiros. "
                "Se os trechos não permitirem responder, retorne indices vazio.")),
            HumanMessage(content=json.dumps({"pergunta": question, "trechos": [{"indice": i, "texto": p["text"]} for i, p in enumerate(passages, 1)]}, ensure_ascii=False)),
        ]
        llm = get_llm().bind(format="json")
        indices = None
        selection_failure = "invalid_response"
        for attempt in range(2):
            attempt_messages = messages
            if attempt == 1:
                attempt_messages = [
                    SystemMessage(content=("A seleção anterior ficou vazia ou inválida. Reavalie a pergunta completa: "
                        "identifique internamente cada aspecto factual solicitado e selecione os índices dos trechos "
                        "que sustentam semanticamente esses aspectos. Se a pergunta tiver mais de uma parte, verifique "
                        "que os trechos selecionados cobrem cada parte. Não inclua trechos apenas por compartilharem "
                        "palavras; não complete lacunas com conhecimento próprio; não escolha trechos irrelevantes ou "
                        "contraditórios. Se a evidência não sustentar todos os aspectos, retorne índices vazio. "
                        "Retorne somente JSON no formato {\"indices\": [números inteiros]}, com no máximo cinco índices.")),
                    *messages[1:],
                ]
            response = await asyncio.wait_for(llm.ainvoke(attempt_messages), timeout=60)
            try:
                data = json.loads(_message_text(response))
            except (ValueError, TypeError):
                data = None
            candidate = data.get("indices") if isinstance(data, dict) else None
            valid = (isinstance(candidate, list) and 0 < len(candidate) <= 5
                     and all(type(index) is int and 1 <= index <= len(passages) for index in candidate))
            if valid:
                indices = candidate
                break
            if isinstance(candidate, list) and not candidate:
                selection_failure = "empty_selection"
            elif isinstance(candidate, list):
                selection_failure = "invalid_indices"
            elif data is None:
                selection_failure = "invalid_json"
            else:
                selection_failure = "invalid_schema"
            if attempt == 0:
                logger.warning("Seletor de trechos falhou (%s); repetindo uma vez", selection_failure)
        if indices is None:
            logger.warning("Seletor de trechos falhou novamente (%s); usando fallback conservador", selection_failure)
            return fallback
        selected = [passages[i - 1] for i in dict.fromkeys(indices)]
        excerpts = "\n\n".join(f'> {passage["text"]}' for passage in selected)
        citations = dict.fromkeys(passage["citation"] for passage in selected)
        sources = "\n".join(f"Fonte — {citation}" for citation in citations)
        return f"{excerpts}\n\nFontes:\n{sources}"
    except Exception:
        logger.warning("Falha ao reconstruir referências recuperadas", exc_info=True)
        return fallback


def _remove_unsolicited_fgc(answer: str, results: list[ToolMessage], question: str) -> str:
    names = {result.name for result in results}
    if not ({"simulate_cdb", "simulate_cdb_cdi"} & names and "get_stock_quote" in names):
        return answer
    if re.search(r"\b(FGC|garantia|proteção|cobertura)\b", question, re.I):
        return answer
    # Drop only the sentence containing the unsolicited claim, preserving other items.
    sentences = re.split(r"(?<=[.!?])\s+|\n", answer)
    return "\n".join(sentence for sentence in sentences if not re.search(r"\bFGC\b|Fundo Garantidor", sentence, re.I))


def _correct_simulation_tax(answer: str, results: list[ToolMessage]) -> str:
    """Remove a spurious tax-credit interpretation using the provider's tax field."""
    matches = [r for r in results if r.name in {"simulate_cdb", "simulate_cdb_cdi"} and r.status == "success"]
    if len(matches) != 1:
        return answer
    try:
        data = json.loads(matches[0].content)
        taxes = [e for e in data.get("breakdown", []) if isinstance(e, dict) and e.get("key") == "income_tax" and e.get("unit") == "BRL"]
        if len(taxes) != 1 or not isinstance(taxes[0].get("value"), (int, float)) or isinstance(taxes[0]["value"], bool) or taxes[0]["value"] >= 0:
            return answer
        value = f'{abs(taxes[0]["value"]):,.2f}'.replace(',', '_').replace('.', ',').replace('_', '.')
        lines = []
        for line in answer.splitlines():
            if re.search(r"\b(imposto|IR)\b", line, re.I) and re.search(r"crédito|isenção|isento", line, re.I):
                lines.append(f'Imposto descontado: R$ {value}.')
            else:
                lines.append(line)
        return "\n".join(lines)
    except (TypeError, ValueError, KeyError):
        return answer


def _chat_events(body: ChatRequest, request: Request):
    started = perf_counter()
    logger.info("Chat request started chat_id=%s", body.chat_id)
    chat_id = str(body.chat_id)
    config = {"configurable": {"thread_id": body.chat_id}}

    async def events():
        yield _event(type="start", chat_id=chat_id)
        try:
            # Buffer model messages until the run completes: text before a tool call
            # is intermediate and must not be shown as a final financial answer.
            text_filter = _VisibleTextFilter()
            current_id = None
            candidate = []
            tool_calls = 0
            tool_results = []
            async for message, metadata in request.app.state.agent.astream(
                {"messages": [{"role": "user", "content": body.message}]},
                config=config, stream_mode="messages",
            ):
                if isinstance(message, ToolMessage):
                    tool_results.append(message)
                    logger.info("Tool result chat_id=%s tool=%s status=%s", chat_id, message.name, message.status)
                    continue
                if not isinstance(message, AIMessage):
                    continue
                reason = message.response_metadata.get("done_reason")
                if reason:
                    logger.info("Model generation ended chat_id=%s reason=%s output_tokens=%s",
                                chat_id, reason, message.response_metadata.get("eval_count"))
                    if reason == "length":
                        logger.warning("Model output truncated chat_id=%s", chat_id)
                        yield _event(type="error", message="A resposta excedeu o limite de geração e ficou incompleta. Tente novamente ou divida a pergunta.")
                        return
                if message.id != current_id:
                    text_filter = _VisibleTextFilter()
                    candidate = []
                    current_id = message.id
                if message.tool_calls or message.invalid_tool_calls or getattr(message, "tool_call_chunks", None):
                    candidate = []
                    tool_calls += len(message.tool_calls or message.invalid_tool_calls or [])
                    continue
                text = text_filter.feed(_message_text(message))
                if text:
                    candidate.append(text)
            candidate.append(text_filter.finish())
            answer = "".join(candidate)
            if not answer.strip():
                logger.warning("Agent returned no visible response chat_id=%s", chat_id)
                yield _event(type="error", message="Não foi possível gerar uma resposta completa. Tente novamente.")
                return
            quote_fallback = missing_quote_evidence_response(
                body.message, (result.name for result in tool_results)
            )
            if quote_fallback is not None:
                logger.warning("Stock quote request completed without quote-tool evidence chat_id=%s", chat_id)
                answer = quote_fallback
            else:
                answer = await _repair_corpus_references(answer, tool_results, body.message)
                answer = _correct_simulation_tax(answer, tool_results)
                answer = _remove_unsolicited_fgc(answer, tool_results, body.message)
                evidence = _tool_evidence(tool_results)
                if evidence:
                    answer += "\n\n" + "\n\n".join(evidence)
            yield _event(type="delta", message=answer)
            logger.info("Agent completed chat_id=%s tool_calls=%s", chat_id, tool_calls)
        except Exception:
            logger.exception("Chat request failed chat_id=%s", chat_id)
            yield _event(type="error", message="Não foi possível concluir a resposta. Tente novamente.")
            return
        logger.info("Chat request completed chat_id=%s duration_ms=%.1f", chat_id, (perf_counter() - started) * 1000)
        yield _event(type="done", chat_id=chat_id)

    return events()


@app.post("/chat", response_class=StreamingResponse, responses={200: {"content": {"application/x-ndjson": {}}}})
async def chat(body: ChatRequest, request: Request):
    return StreamingResponse(_chat_events(body, request), media_type="application/x-ndjson")


@app.post("/direct-chat", response_model=ChatResponse)
async def direct_chat(body: ChatRequest, request: Request):
    """Return the completed answer as a single JSON object."""
    answer = []
    async for line in _chat_events(body, request):
        event = json.loads(line)
        if event["type"] == "delta":
            answer.append(event["message"])
        elif event["type"] == "error":
            raise HTTPException(status_code=502, detail=event["message"])
    return ChatResponse(message="".join(answer), chat_id=body.chat_id)
