import json
import unittest
from unittest.mock import patch

from langchain.messages import ToolMessage

from investiq.agent.agent import get_agent, present_b3_quote, present_international_quote


class StockPresentationTests(unittest.IsolatedAsyncioTestCase):
    async def test_quote_presenters_are_registered_on_agent(self):
        with patch("investiq.agent.agent.get_llm"), patch("investiq.agent.agent.create_agent") as create:
            get_agent(checkpointer=None)
        middleware = create.call_args.kwargs["middleware"]
        self.assertIn(present_b3_quote, middleware)
        self.assertIn(present_international_quote, middleware)

    async def test_b3_failure_preserves_provider_message(self):
        payload = {"status": "unavailable", "error": "Cotação indisponível para a credencial ou plano configurado.",
                   "source": "https://example.org"}
        result = await present_b3_quote.abefore_model(
            {"messages": [ToolMessage(content=json.dumps(payload), name="get_stock_quote", tool_call_id="1")]}, None)
        self.assertIn(payload["error"], result["messages"][0].content)

    async def test_b3_candidates_do_not_assign_classes(self):
        payload = {"status": "ambiguous", "candidates": [{"ticker": "PETR3"}, {"ticker": "PETR4"}],
                   "source": "https://example.org"}
        result = await present_b3_quote.abefore_model(
            {"messages": [ToolMessage(content=json.dumps(payload), name="get_stock_quote", tool_call_id="1")]}, None)
        self.assertIn("PETR3, PETR4", result["messages"][0].content)
        self.assertIn("não informa a classe", result["messages"][0].content)

    async def test_us_preserves_reference_date_and_source(self):
        payload = {"status": "ok", "source": "https://example.org", "fetched_at": "2026-11-26T12:00:00+00:00",
                   "quotes": [{"symbol": "GOOG", "instrument_name": "Alphabet", "exchange": "NASDAQ",
                               "price": "123.45", "currency": "USD", "reference_at": "2026-11-25T20:59:00+00:00",
                               "reference_kind": "last_quote_at", "warning": "Atraso desconhecido."}]}
        result = await present_international_quote.abefore_model(
            {"messages": [ToolMessage(content=json.dumps(payload), name="get_us_stock_quote", tool_call_id="1")]}, None)
        answer = result["messages"][0].content
        self.assertIn("2026-11-25T20:59:00+00:00", answer)
        self.assertIn("https://example.org", answer)
        self.assertIn("Atraso desconhecido", answer)
