import json
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch
from uuid import UUID, uuid4

from fastapi.testclient import TestClient
from langchain.messages import AIMessage, AIMessageChunk, HumanMessage, ToolMessage

from investiq.api.main import app, _check_corpus_references, _tool_evidence, _repair_corpus_references, _remove_unsolicited_fgc, _correct_simulation_tax
from investiq.agent.agent import _has_other_request
from investiq.agent.quote_evidence_guard import MISSING_QUOTE_EVIDENCE


class FakeAgent:
    def __init__(self, fail=False):
        self.calls = []
        self.fail = fail

    async def astream(self, inputs, *, config, stream_mode):
        self.calls.append((inputs, config, stream_mode))
        yield AIMessageChunk(content="", tool_call_chunks=[{"name": "lookup", "args": "{}", "id": "1", "index": 0}]), {}
        yield ToolMessage(content="tool secret", tool_call_id="1"), {}
        yield AIMessageChunk(content="<thi", id="answer"), {}
        yield AIMessageChunk(content="nk>secret</th", id="answer"), {}
        yield AIMessageChunk(content="ink>Ol", id="answer"), {}
        yield AIMessageChunk(content="á!", id="answer"), {}
        if self.fail:
            raise RuntimeError("private failure")


class CorpusRepairTests(unittest.IsolatedAsyncioTestCase):
    async def test_diversification_compound_question_uses_only_retrieved_passage_covering_both_parts(self):
        content = ("Distribuir recursos entre emissores, setores e classes com comportamentos diferentes "
                   "pode reduzir a concentração, sem eliminar perdas ou riscos comuns ao mercado.")
        result = ToolMessage(name="search_investment_documents", tool_call_id="1", content=json.dumps({
            "chunks": [{"citation": "riscos/diversificacao.md, seção «Diversificação»", "content": content}]
        }))
        with patch('investiq.api.main.get_llm', side_effect=AssertionError("covered question should be deterministic")):
            answer = await _repair_corpus_references(
                "Resposta incompleta", [result],
                "O que é diversificação de investimentos e quais riscos ela não elimina?",
            )
        self.assertIn(f"> {content}", answer)
        self.assertIn("Fonte — riscos/diversificacao.md, seção «Diversificação»", answer)
        self.assertNotIn("Resposta incompleta", answer)

    async def test_diversification_compound_question_falls_back_when_either_part_is_missing(self):
        result = ToolMessage(name="search_investment_documents", tool_call_id="1", content=json.dumps({
            "chunks": [{"citation": "base.md, seção A", "content":
                        "Distribuir recursos entre setores pode reduzir a concentração dos investimentos."}]
        }))
        with patch('investiq.api.main.get_llm', side_effect=AssertionError("insufficient evidence must not be guessed")):
            answer = await _repair_corpus_references(
                "Resposta sem suporte", [result],
                "O que é diversificação de investimentos e quais riscos ela não elimina?",
            )
        self.assertIn("Não foi possível confirmar trechos suficientes", answer)
        self.assertNotIn("Resposta sem suporte", answer)
        self.assertNotIn("Fonte — base.md", answer)

    async def test_fgc_scope_question_returns_only_retrieved_limits_and_conditions(self):
        chunks = [
            {"citation": "riscos/garantias-fgc.md, seção «Limites da garantia ordinária»",
             "content": "## Limites da garantia ordinária\n\nPara pessoa elegível, o limite geral é de R$ 250 mil por CPF ou CNPJ e instituição ou conglomerado financeiro, considerando a soma dos créditos elegíveis. Existe também teto global de R$ 1 milhão em garantias pagas a cada quatro anos."},
            {"citation": "riscos/garantias-fgc.md, seção «FGC: cobertura e limites»",
             "content": "# FGC: cobertura e limites\n\nO FGC garante créditos elegíveis em instituições associadas nos eventos previstos em seu regulamento."},
            {"citation": "fundos/fundos-fii-etf.md, seção «Fundos de investimento»",
             "content": "## Fundos de investimento\n\nFundos de investimento, debêntures, ações e títulos públicos não são cobertos pelo FGC; cotas podem perder valor."},
        ]
        result = ToolMessage(name="search_investment_documents", tool_call_id="1", content=json.dumps({"chunks": chunks}))
        with patch('investiq.api.main.get_llm', side_effect=AssertionError("FGC scope answer must be deterministic")):
            answer = await _repair_corpus_references("Resposta genérica", [result],
                "O FGC garante qualquer investimento sem limite de valor e sem condições?")
        self.assertIn("R$ 250 mil por CPF ou CNPJ", answer)
        self.assertIn("R$ 1 milhão", answer)
        self.assertIn("créditos elegíveis em instituições associadas", answer)
        self.assertIn("não são cobertos pelo FGC", answer)
        self.assertEqual(answer.count("Fonte —"), 3)
        self.assertNotIn("Resposta genérica", answer)

    async def test_fgc_scope_question_falls_back_when_limit_or_eligibility_is_missing(self):
        result = ToolMessage(name="search_investment_documents", tool_call_id="1", content=json.dumps({
            "chunks": [{"citation": "glossario.pdf, p. 34", "content":
                "O FGC protege depositantes e investidores quando ocorre intervenção ou liquidação de instituição associada. Nem todas as aplicações financeiras são protegidas pelo FGC."}]
        }))
        with patch('investiq.api.main.get_llm', side_effect=AssertionError("insufficient FGC evidence must not be guessed")):
            answer = await _repair_corpus_references("Resposta genérica", [result],
                "O FGC garante qualquer investimento sem limite de valor e sem condições?")
        self.assertIn("Não foi possível confirmar trechos suficientes", answer)
        self.assertNotIn("R$", answer)
        self.assertNotIn("Resposta genérica", answer)

    async def test_empty_semantic_selection_retries_once_then_quotes_only_selected_evidence(self):
        content = ("Inflação\n\nÉ o aumento contínuo e generalizado do preço dos bens e serviços.\n\n"
                   "Exemplo: por causa da inflação, gasto mais para comprar as mesmas coisas.")
        result = ToolMessage(name="search_investment_documents", tool_call_id="1", content=json.dumps({
            "chunks": [{"citation": "fundamentos/glossario_cidadania_financeira.pdf, p. 37", "content": content}]
        }))
        llm = SimpleNamespace(ainvoke=AsyncMock(side_effect=[
            AIMessage(content=json.dumps({"indices": []})),
            AIMessage(content=json.dumps({"indices": [1, 2]})),
        ]))
        with patch('investiq.api.main.get_llm', return_value=SimpleNamespace(bind=lambda **kwargs: llm)):
            answer = await _repair_corpus_references("Resposta não verificada", [result], "O que é inflação e como afeta o poder de compra?")
        self.assertEqual(llm.ainvoke.await_count, 2)
        retry_messages = llm.ainvoke.await_args_list[1].args[0]
        self.assertIn("identifique internamente cada aspecto factual solicitado", retry_messages[0].content)
        self.assertIn("não complete lacunas com conhecimento próprio", retry_messages[0].content)
        self.assertIn("O que é inflação e como afeta o poder de compra?", retry_messages[1].content)
        self.assertIn("> É o aumento contínuo e generalizado do preço dos bens e serviços.", answer)
        self.assertIn("> Exemplo: por causa da inflação, gasto mais para comprar as mesmas coisas.", answer)
        self.assertIn("Fonte — fundamentos/glossario_cidadania_financeira.pdf, p. 37", answer)
        self.assertNotIn("Resposta não verificada", answer)

    async def test_invalid_semantic_selection_retries_once_then_keeps_conservative_fallback(self):
        result = ToolMessage(name="search_investment_documents", tool_call_id="1", content=json.dumps({
            "chunks": [{"citation": "base.md, seção A", "content": "Trecho suficientemente longo, mas que não responde à pergunta."}]
        }))
        llm = SimpleNamespace(ainvoke=AsyncMock(side_effect=[
            AIMessage(content=json.dumps({"indices": [99]})),
            AIMessage(content=json.dumps({"indices": []})),
        ]))
        with self.assertLogs('uvicorn.error.investiq.api.main', level='WARNING') as captured:
            with patch('investiq.api.main.get_llm', return_value=SimpleNamespace(bind=lambda **kwargs: llm)):
                answer = await _repair_corpus_references("Resposta não verificada", [result], "Pergunta sem suporte?")
        self.assertEqual(llm.ainvoke.await_count, 2)
        log_text = " ".join(captured.output)
        self.assertIn("empty_selection", log_text)
        self.assertNotIn("Pergunta sem suporte", log_text)
        self.assertNotIn("Trecho suficientemente longo", log_text)
        self.assertIn("Não foi possível confirmar trechos suficientes", answer)
        self.assertNotIn("Resposta não verificada", answer)

    async def test_repair_groups_deduplicated_sources_after_all_passages(self):
        chunks = [
            {"citation": "base.md, seção A", "content": "Primeiro trecho suficientemente longo para ser selecionado."},
            {"citation": "base.md, seção B", "content": "Segundo trecho suficientemente longo para ser selecionado."},
            {"citation": "base.md, seção A", "content": "Terceiro trecho suficientemente longo para ser selecionado."},
        ]
        result = ToolMessage(name="search_investment_documents", tool_call_id="1", content=json.dumps({"chunks": chunks}))
        llm = SimpleNamespace(ainvoke=AsyncMock(return_value=AIMessage(content=json.dumps({"indices": [1, 2, 3]}))))
        with patch('investiq.api.main.get_llm', return_value=SimpleNamespace(bind=lambda **kwargs: llm)):
            answer = await _repair_corpus_references("Resposta", [result], "Pergunta?")
        self.assertLess(answer.index("Terceiro trecho"), answer.index("Fontes:"))
        self.assertEqual(answer.count("Fonte — base.md, seção A"), 1)
        self.assertEqual(answer.count("Fonte — base.md, seção B"), 1)
        self.assertEqual(_check_corpus_references(answer, [result]), answer)

    async def test_repair_checks_literal_quote_and_location(self):
        result = ToolMessage(name="search_investment_documents", tool_call_id="1", content=json.dumps({"chunks": [{"citation": "base.md, seção A", "content": "Uma frase suficientemente longa\n  para ser selecionada e verificável."}]}))
        payload = {"indices": [1]}
        llm = SimpleNamespace(ainvoke=AsyncMock(return_value=AIMessage(content=json.dumps(payload))))
        with patch('investiq.api.main.get_llm', return_value=SimpleNamespace(bind=lambda **kwargs: llm)):
            answer = await _repair_corpus_references("Resposta\nFonte — inventada", [result], "Pergunta?")
            self.assertIn("Fonte — base.md, seção A", answer)
            self.assertIn("Uma frase suficientemente longa para ser selecionada e verificável.", answer)
            self.assertNotIn("Resposta", answer)
            payload['indices'] = [2]
            llm.ainvoke.return_value = AIMessage(content=json.dumps(payload))
            answer = await _repair_corpus_references("Resposta\nFonte — inventada", [result], "Pergunta?")
            self.assertIn("Não foi possível", answer)


class ChatStreamTests(unittest.TestCase):
    def test_negative_tax_is_not_described_as_credit(self):
        result = ToolMessage(name="simulate_cdb", tool_call_id="1", content=json.dumps({"breakdown": [{"key": "income_tax", "unit": "BRL", "value": -210}]}))
        answer = _correct_simulation_tax("Imposto: -210 (isenção pelo prazo).\nSaldo: 10990.", [result])
        self.assertIn("Imposto descontado: R$ 210,00", answer)
        self.assertNotIn("isenção", answer)
        self.assertIn("Saldo: 10990", answer)

    def test_unrequested_fgc_claim_removed_from_composite_response(self):
        results = [ToolMessage(name="simulate_cdb", tool_call_id="1", content="{}"), ToolMessage(name="get_stock_quote", tool_call_id="2", content="{}")]
        answer = "Simulação disponível. CDB tem garantia FGC até R$ 250 mil. Cotação disponível."
        filtered = _remove_unsolicited_fgc(answer, results, "Simule e consulte PETR4")
        self.assertIn("Simulação disponível", filtered)
        self.assertIn("Cotação disponível", filtered)
        self.assertNotIn("FGC", filtered)
        self.assertEqual(_remove_unsolicited_fgc(answer, results, "E a garantia do FGC?"), answer)

    def test_simulation_does_not_short_circuit_known_composite_request(self):
        state = {"messages": [HumanMessage(content="Simule um CDB e informe a cotação de PETR4.")]}
        self.assertTrue(_has_other_request(state, {"cdb"}))
        self.assertFalse(_has_other_request({"messages": [HumanMessage(content="Simule um CDB por 12 meses.")]}, {"cdb"}))

    def test_corpus_reference_check_only_validates_identity(self):
        tool = ToolMessage(name="search_investment_documents", tool_call_id="1", content=json.dumps({"chunks": [{"citation": "base.md, seção A", "content": "Evidência"}]}))
        self.assertEqual(_check_corpus_references("Resposta\nFonte — base.md, seção A", [tool]), "Resposta\nFonte — base.md, seção A")
        self.assertIn("Não foi possível", _check_corpus_references("Resposta\nFonte — inventada", [tool]))
        self.assertEqual(_tool_evidence([tool]), [])
        other = ToolMessage(name="other", tool_call_id="2", content="{}")
        self.assertEqual(_check_corpus_references("Resposta mista", [tool, other]), "Resposta mista")

    def test_indicator_evidence_keeps_source_unit_and_collection(self):
        payload = {"indicator": "CDI", "value": 0.05, "unit": "% ao dia", "reference_date": "2026-11-26", "source": "BCB", "fetched_at": "2026-11-27T12:00:00Z"}
        result = _tool_evidence([ToolMessage(name="get_cdi_rate", tool_call_id="1", content=json.dumps(payload))])
        self.assertEqual(len(result), 1)
        for item in ("0.05", "% ao dia", "2026-11-26", "BCB", "2026-11-27T12:00:00Z"):
            self.assertIn(item, result[0])

    def setUp(self):
        self.agent = FakeAgent()
        app.state.agent = self.agent
        self.client = TestClient(app)

    def test_stream_and_continue_thread(self):
        response = self.client.post("/chat", json={"message": "  Oi  "})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.headers["content-type"], "application/x-ndjson")
        events = [json.loads(line) for line in response.text.splitlines()]
        chat_id = UUID(events[0]["chat_id"])
        self.assertEqual(events, [{"type": "start", "chat_id": str(chat_id)}, {"type": "delta", "message": "Olá!"}, {"type": "done", "chat_id": str(chat_id)}])
        self.assertEqual(self.agent.calls[0], ({"messages": [{"role": "user", "content": "Oi"}]}, {"configurable": {"thread_id": chat_id}}, "messages"))
        followup = self.client.post("/chat", json={"message": "E depois?", "chat_id": str(chat_id)})
        self.assertEqual(json.loads(followup.text.splitlines()[-1])["chat_id"], str(chat_id))
        self.assertEqual(self.agent.calls[1][1]["configurable"]["thread_id"], chat_id)

    def test_failure_is_an_error_event_without_done_or_exception_details(self):
        app.state.agent = FakeAgent(fail=True)
        response = self.client.post("/chat", json={"message": "Oi", "chat_id": str(uuid4())})
        events = [json.loads(line) for line in response.text.splitlines()]
        self.assertEqual([event["type"] for event in events], ["start", "error"])
        self.assertNotIn("private failure", response.text)

    def test_middleware_message_and_reasoning_blocks(self):
        class MiddlewareAgent:
            async def astream(self, inputs, *, config, stream_mode):
                yield AIMessage(content=[{"type": "reasoning", "reasoning": "secret"}, {"type": "text", "text": "Resposta"}], id="middleware"), {}

        app.state.agent = MiddlewareAgent()
        response = self.client.post("/chat", json={"message": "Oi"})
        events = [json.loads(line) for line in response.text.splitlines()]
        self.assertEqual(events[1], {"type": "delta", "message": "Resposta"})
        self.assertNotIn("secret", response.text)

    def test_intermediate_text_is_not_exposed(self):
        class MultiStepAgent:
            async def astream(self, inputs, *, config, stream_mode):
                yield AIMessageChunk(content="CDI anual inventado", id="first"), {}
                yield AIMessageChunk(content="", id="first", tool_call_chunks=[{"name": "compare", "args": "{}", "id": "1", "index": 0}]), {}
                yield ToolMessage(content="dados", tool_call_id="1", name="compare"), {}
                yield AIMessageChunk(content="Resposta final", id="final"), {}

        app.state.agent = MultiStepAgent()
        response = self.client.post("/chat", json={"message": "Compare"})
        events = [json.loads(line) for line in response.text.splitlines()]
        self.assertEqual(events[1], {"type": "delta", "message": "Resposta final"})
        self.assertNotIn("inventado", response.text)

    def test_model_length_limit_never_delivers_partial_answer_or_done(self):
        class TruncatedAgent:
            async def astream(self, inputs, *, config, stream_mode):
                yield AIMessageChunk(content="Vencimento: 27/11/20", id="answer"), {}
                yield AIMessageChunk(content="", id="answer", response_metadata={"done_reason": "length", "eval_count": 12}), {}

        app.state.agent = TruncatedAgent()
        response = self.client.post("/chat", json={"message": "Compare"})
        events = [json.loads(line) for line in response.text.splitlines()]
        self.assertEqual([event["type"] for event in events], ["start", "error"])
        self.assertIn("incompleta", events[-1]["message"])
        self.assertNotIn("27/11/20", response.text)

    def test_empty_response_is_not_success(self):
        class EmptyAgent:
            async def astream(self, inputs, *, config, stream_mode):
                yield AIMessageChunk(content="", id="answer", response_metadata={"done_reason": "stop"}), {}

        app.state.agent = EmptyAgent()
        response = self.client.post("/chat", json={"message": "Oi"})
        events = [json.loads(line) for line in response.text.splitlines()]
        self.assertEqual([event["type"] for event in events], ["start", "error"])

    def test_validation_precedes_stream(self):
        for body in ({"message": "  "}, {"message": "Oi", "chat_id": "invalid"}):
            self.assertEqual(self.client.post("/chat", json=body).status_code, 422)
        self.assertEqual(self.agent.calls, [])

    def test_direct_chat_returns_json_and_continues_thread(self):
        response = self.client.post("/direct-chat", json={"message": "  Oi  "})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.headers["content-type"], "application/json")
        chat_id = UUID(response.json()["chat_id"])
        self.assertEqual(response.json(), {"message": "Olá!", "chat_id": str(chat_id)})
        followup = self.client.post("/direct-chat", json={"message": "E depois?", "chat_id": str(chat_id)})
        self.assertEqual(followup.json()["chat_id"], str(chat_id))
        self.assertEqual(self.agent.calls[1][1]["configurable"]["thread_id"], chat_id)

    def test_both_chat_endpoints_replace_unsupported_quote_claim_when_no_quote_tool_ran(self):
        class NoQuoteEvidenceAgent:
            async def astream(self, inputs, *, config, stream_mode):
                yield AIMessageChunk(
                    content="Não encontrei XYZINVALID123 em nenhuma bolsa brasileira ou externa.",
                    id="answer",
                ), {}

        question = "Qual é o preço atual da ação XYZINVALID123? Informe se não encontrar dados confiáveis."
        for endpoint in ("/chat", "/direct-chat"):
            with self.subTest(endpoint=endpoint):
                app.state.agent = NoQuoteEvidenceAgent()
                response = self.client.post(endpoint, json={"message": question})
                self.assertEqual(response.status_code, 200)
                if endpoint == "/chat":
                    events = [json.loads(line) for line in response.text.splitlines()]
                    answer = next(event["message"] for event in events if event["type"] == "delta")
                else:
                    answer = response.json()["message"]
                self.assertEqual(answer, MISSING_QUOTE_EVIDENCE)
                self.assertNotIn("Não encontrei", answer)
                self.assertNotIn("nenhuma bolsa", answer)

    def test_direct_chat_errors_and_validation(self):
        for body in ({"message": "  "}, {"message": "Oi", "chat_id": "invalid"}):
            self.assertEqual(self.client.post("/direct-chat", json=body).status_code, 422)
        self.assertEqual(self.agent.calls, [])
        app.state.agent = FakeAgent(fail=True)
        response = self.client.post("/direct-chat", json={"message": "Oi"})
        self.assertEqual(response.status_code, 502)
        self.assertNotIn("private failure", response.text)

    def test_root(self):
        self.assertEqual(self.client.get("/").json(), {"message": "Hello World"})
