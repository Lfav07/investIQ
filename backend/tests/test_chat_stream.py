import json
import unittest
from uuid import UUID, uuid4

from fastapi.testclient import TestClient
from langchain.messages import AIMessage, AIMessageChunk, ToolMessage

from investiq.api.main import app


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


class ChatStreamTests(unittest.TestCase):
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
