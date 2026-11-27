import logging
import json
import re
import asyncio
from contextlib import asynccontextmanager
from time import perf_counter

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import StreamingResponse
from langchain.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage
from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver

from investiq.agent.agent import DB_URI, get_agent, get_llm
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
    try:
        response = await asyncio.wait_for(get_llm().bind(format="json").ainvoke([
            SystemMessage(content=("Selecione os trechos que respondem à pergunta. Selecione todos os aspectos pedidos, "
                "inclusive definição e finalidade quando existirem. Não escolha passagens que acrescentem "
                "assuntos não pedidos, como garantia ou liquidez, nem que contradigam outras mais específicas. "
                "Não responda com suas palavras. Retorne apenas JSON com indices: uma lista de números inteiros. "
                "Se os trechos não permitirem responder, retorne indices vazio.")),
            HumanMessage(content=json.dumps({"pergunta": question, "trechos": [{"indice": i, "texto": p["text"]} for i, p in enumerate(passages, 1)]}, ensure_ascii=False)),
        ]), timeout=60)
        data = json.loads(_message_text(response))
        indices = data["indices"]
        if not isinstance(indices, list) or not indices or len(indices) > 5 or any(type(i) is not int or not 1 <= i <= len(passages) for i in indices):
            return fallback
        return "\n\n".join(f'> {passages[i-1]["text"]}\n\nFonte — {passages[i-1]["citation"]}' for i in dict.fromkeys(indices))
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
