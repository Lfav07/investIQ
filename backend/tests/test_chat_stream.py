import json
import unittest
from uuid import UUID, uuid4

from fastapi.testclient import TestClient
from langchain.messages import AIMessage, ToolMessage

from investiq.api.main import app


class FakeAgent:
    def __init__(self, fail=False):
        self.calls = []
        self.fail = fail

    async def astream(self, inputs, *, config, stream_mode):
        self.calls.append((inputs, config, stream_mode))
        yield {"model": {"messages": [AIMessage(content="secret", tool_calls=[{"name": "lookup", "args": {}, "id": "1"}])]}}
        yield {"tools": {"messages": [ToolMessage(content="tool secret", tool_call_id="1")]}}
        yield {"middleware": {"messages": [AIMessage(content=[{"type": "reasoning", "reasoning": "secret"}, {"type": "text", "text": "Olá!"}])]}}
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
        self.assertEqual(self.agent.calls[0], ({"messages": [{"role": "user", "content": "Oi"}]}, {"configurable": {"thread_id": chat_id}}, "updates"))
        followup = self.client.post("/chat", json={"message": "E depois?", "chat_id": str(chat_id)})
        self.assertEqual(json.loads(followup.text.splitlines()[-1])["chat_id"], str(chat_id))
        self.assertEqual(self.agent.calls[1][1]["configurable"]["thread_id"], chat_id)

    def test_failure_is_an_error_event_without_done_or_exception_details(self):
        app.state.agent = FakeAgent(fail=True)
        response = self.client.post("/chat", json={"message": "Oi", "chat_id": str(uuid4())})
        events = [json.loads(line) for line in response.text.splitlines()]
        self.assertEqual([event["type"] for event in events], ["start", "delta", "error"])
        self.assertNotIn("private failure", response.text)

    def test_validation_precedes_stream(self):
        for body in ({"message": "  "}, {"message": "Oi", "chat_id": "invalid"}):
            self.assertEqual(self.client.post("/chat", json=body).status_code, 422)
        self.assertEqual(self.agent.calls, [])

    def test_root(self):
        self.assertEqual(self.client.get("/").json(), {"message": "Hello World"})
