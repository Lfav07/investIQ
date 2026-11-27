import json
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch
from uuid import UUID, uuid4

from fastapi.testclient import TestClient
from langchain.messages import AIMessage, AIMessageChunk, HumanMessage, ToolMessage

from investiq.api.main import app, _check_corpus_references, _tool_evidence, _repair_corpus_references, _remove_unsolicited_fgc, _correct_simulation_tax
from investiq.agent.agent import _has_other_request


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
