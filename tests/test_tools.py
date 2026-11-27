import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

import httpx
from pydantic import ValidationError

from investiq.tools import _http
from investiq.tools.get_cdi_rate import get_cdi_rate
from investiq.tools.get_ipca import get_ipca
from investiq.tools.get_selic_rate import get_selic_rate
from investiq.tools.simulate_cdb import simulate_cdb

AsyncClient = httpx.AsyncClient


def client_for(handler):
    return AsyncClient(transport=httpx.MockTransport(handler))


class ToolTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        _http._cache.clear()

    async def test_indicators_parse_units_dates_and_cache(self):
        calls = []

        def handler(request):
            calls.append(request)
            return httpx.Response(200, json=[{"data": "01/01/2026", "valor": "0.14"}])

        with patch("investiq.tools._http.httpx.AsyncClient", side_effect=lambda **_: client_for(handler)):
            for tool, unit in [(get_selic_rate, "% ao ano"), (get_cdi_rate, "% ao dia"), (get_ipca, "% no mês")]:
                result = await tool.ainvoke({})
                self.assertEqual((result["value"], result["reference_date"], result["unit"]), (0.14, "2026-01-01", unit))
                self.assertIn("fetched_at", result)
            await get_ipca.ainvoke({})
        self.assertEqual(len(calls), 3)
        self.assertIn("dataFinal", calls[0].url.params)

    async def test_future_or_unavailable_indicator_returns_error(self):
        tomorrow = (datetime.now(timezone(timedelta(hours=-3))).date() + timedelta(days=1)).strftime("%d/%m/%Y")
        for response in [httpx.Response(200, json=[{"data": tomorrow, "valor": "5"}]), httpx.Response(503)]:
            with patch("investiq.tools._http.httpx.AsyncClient", side_effect=lambda **_: client_for(lambda _: response)):
                self.assertIn("error", await get_selic_rate.ainvoke({}))
        self.assertFalse(_http._cache)

    async def test_simulation_contract_and_caveats(self):
        def handler(request):
            import json
            self.assertEqual(json.loads(request.content), {"principal": 10000, "annual_rate": 12, "months": 24, "type": "cdb"})
            return httpx.Response(200, json={"answer": {"value": 12162.4}, "breakdown": [], "assumptions": ["taxa constante"], "caveats": ["sem IOF"], "currency": "BRL"})

        with patch("investiq.tools.simulate_cdb.httpx.AsyncClient", side_effect=lambda **_: client_for(handler)):
            result = await simulate_cdb.ainvoke({"principal": 10000, "annual_rate": 12, "months": 24})
        self.assertEqual(result["answer"]["value"], 12162.4)
        self.assertIn("IOF", result["warning"])
        self.assertIn("source", result)

    async def test_simulation_invalid_input_and_provider_failure(self):
        with self.assertRaises(ValidationError):
            await simulate_cdb.ainvoke({"principal": -1, "annual_rate": 12, "months": 24})
        with patch("investiq.tools.simulate_cdb.httpx.AsyncClient", side_effect=lambda **_: client_for(lambda _: httpx.Response(200, json={}))):
            self.assertIn("error", await simulate_cdb.ainvoke({"principal": 100, "annual_rate": 12, "months": 12}))

    def test_agent_registers_tools(self):
        from investiq.agent.agent import get_agent

        with patch("investiq.agent.agent.get_llm", return_value="model"), patch("investiq.agent.agent.create_agent") as create:
            get_agent("checkpointer")
        self.assertEqual(
            [tool.name for tool in create.call_args.kwargs["tools"]],
            [
                "get_selic_rate", "get_cdi_rate", "get_ipca", "simulate_cdb",
                "search_investment_documents",
                "get_stock_quote", "get_us_stock_quote", "get_china_stock",
                "get_european_stock_quote",
            ],
        )


if __name__ == "__main__":
    unittest.main()
