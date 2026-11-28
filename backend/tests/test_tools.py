import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock, patch
from types import SimpleNamespace

import httpx
from pydantic import ValidationError

from investiq.tools import _http
from investiq.tools.get_cdi_rate import get_cdi_rate
from investiq.tools.get_ipca import get_ipca
from investiq.tools.get_selic_rate import get_selic_rate
from investiq.tools.simulate_cdb import simulate_cdb, simulate_cdb_cdi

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

    async def test_cdi_simulation_converts_daily_rate_and_propagates_provenance(self):
        today = datetime.now(timezone(timedelta(hours=-3))).date().isoformat()
        daily = ((1.1365 ** (1 / 252)) - 1) * 100
        cdi = {"value": daily, "unit": "% ao dia", "reference_date": today,
               "source": "BCB", "fetched_at": "now"}
        simulation = {"answer": {"net_total": 13000}, "source": "provider", "inputs": {}}
        calculate = AsyncMock(return_value=simulation)
        with patch("investiq.tools.simulate_cdb.get_cdi_rate", SimpleNamespace(ainvoke=AsyncMock(return_value=cdi))), \
             patch("investiq.tools.simulate_cdb.simulate_cdb", SimpleNamespace(ainvoke=calculate)):
            result = await simulate_cdb_cdi.ainvoke({"principal": 10000, "cdi_percent": 110, "months": 24})
        self.assertAlmostEqual(result["annual_rate_percent"], 15.11312197, places=6)
        self.assertAlmostEqual(calculate.await_args.args[0]["annual_rate"], 15.11312197, places=6)
        self.assertEqual(result["cdi"], cdi)
        self.assertEqual(result["cdi_percent"], 110)

    async def test_cdi_simulation_rejects_missing_or_stale_rate(self):
        old = (datetime.now(timezone(timedelta(hours=-3))).date() - timedelta(days=8)).isoformat()
        for cdi in ({"error": "indisponível"}, {"value": 0.05, "unit": "% ao dia", "reference_date": old}):
            calculate = AsyncMock()
            with patch("investiq.tools.simulate_cdb.get_cdi_rate", SimpleNamespace(ainvoke=AsyncMock(return_value=cdi))), \
                 patch("investiq.tools.simulate_cdb.simulate_cdb", SimpleNamespace(ainvoke=calculate)):
                result = await simulate_cdb_cdi.ainvoke({"principal": 10000, "cdi_percent": 110, "months": 24})
            self.assertIn("error", result)
            calculate.assert_not_awaited()

    async def test_q09_recorded_rate_and_provider_values(self):
        from decimal import Decimal, localcontext

        today = datetime.now(timezone(timedelta(hours=-3))).date().isoformat()
        cdi = {"value": 0.050788, "unit": "% ao dia", "reference_date": today,
               "source": "BCB", "fetched_at": "now"}
        provider = {"answer": {"key": "net_total", "value": 11246.83, "unit": "BRL"},
                    "breakdown": [{"key": "gross_return", "value": 1511.31, "unit": "BRL"},
                                  {"key": "income_tax", "value": -264.48, "unit": "BRL"}]}
        calculate = AsyncMock(return_value=provider)
        with patch("investiq.tools.simulate_cdb.get_cdi_rate", SimpleNamespace(ainvoke=AsyncMock(return_value=cdi))), \
             patch("investiq.tools.simulate_cdb.simulate_cdb", SimpleNamespace(ainvoke=calculate)):
            result = await simulate_cdb_cdi.ainvoke({"principal": 10000, "cdi_percent": 110, "months": 12})
        with localcontext() as context:
            context.prec = 40
            annual = (1 + Decimal("0.050788") / 100 * Decimal("1.10")) ** 252 - 1
            gross = (Decimal(10000) * annual).quantize(Decimal("0.01"))
            tax = (gross * Decimal("0.175")).quantize(Decimal("0.01"))
        self.assertAlmostEqual(result["annual_rate_percent"], float(annual * 100), places=10)
        self.assertEqual(Decimal(str(provider["breakdown"][0]["value"])), gross)
        self.assertEqual(Decimal(str(provider["breakdown"][1]["value"])), -tax)
        self.assertEqual(Decimal(str(provider["answer"]["value"])), Decimal(10000) + gross - tax)

    async def test_cdi_presentation_uses_tool_result_without_model_comparison(self):
        import json
        from langchain.messages import ToolMessage
        from investiq.agent.agent import present_cdi_simulation

        data = {"cdi": {"value": 0.05, "reference_date": "2026-11-25", "fetched_at": "2026-11-27T01:10:00+00:00", "source": "BCB"},
                "inputs": {"principal": 10000, "months": 24}, "cdi_percent": 110,
                "annual_rate_percent": 15.1131,
                "answer": {"key": "net_total", "label": "Quanto você tem no fim do prazo", "value": 12763.37, "unit": "BRL"},
                "breakdown": [{"key": "gross_return", "value": 3250.0, "unit": "BRL"},
                              {"key": "income_tax", "value": -486.63, "unit": "BRL"}],
                "cdi_assumption": "CDI constante", "warning": "Estimativa", "source": "FalaZuki"}
        state = {"messages": [ToolMessage(content=json.dumps(data), name="simulate_cdb_cdi", tool_call_id="1")]}
        result = await present_cdi_simulation.abefore_model(state, None)
        self.assertEqual(result["jump_to"], "end")
        text = result["messages"][0].content
        self.assertIn("25/11/2026", text)
        self.assertIn("26/11/2026 às 22:10 (UTC-3)", text)
        self.assertIn("Valor investido: R$ 10.000,00", text)
        self.assertIn("Saldo líquido final: R$ 12.763,37", text)
        self.assertIn("Rendimento bruto: R$ 3.250,00", text)
        self.assertIn("Imposto descontado: R$ -486,63", text)
        self.assertIn("Fonte do CDI: BCB", text)
        self.assertIn("Fonte da simulação: FalaZuki", text)
        self.assertIn("CDI constante", text)
        self.assertNotIn("poupança", text)
        self.assertNotIn('"key"', text)

    async def test_cdi_presentation_rejects_missing_or_conflicting_net_total(self):
        import json
        from langchain.messages import ToolMessage
        from investiq.agent.agent import present_cdi_simulation

        base = {"cdi": {}, "inputs": {}, "answer": {"key": "net_total", "value": 10, "unit": "BRL"}}
        for answer, breakdown in [({"key": "net_total", "value": 10, "unit": "%"}, []),
                                  (base["answer"], [{"key": "net_total", "value": 11, "unit": "BRL"}])]:
            payload = {**base, "answer": answer, "breakdown": breakdown}
            state = {"messages": [ToolMessage(content=json.dumps(payload), name="simulate_cdb_cdi", tool_call_id="1")]}
            result = await present_cdi_simulation.abefore_model(state, None)
            self.assertIn("Não foi possível confirmar", result["messages"][0].content)

    async def test_fixed_cdb_presentation_preserves_provider_values_and_limitations(self):
        import json
        from langchain.messages import ToolMessage
        from investiq.agent.agent import present_fixed_cdb_simulation

        data = {"inputs": {"principal": 10000, "annual_rate_percent": 12, "months": 12},
                "answer": {"key": "net_total", "value": 10990, "unit": "BRL"},
                "breakdown": [{"key": "gross_return", "value": 1200, "unit": "BRL"},
                              {"key": "income_tax", "value": -210, "unit": "BRL"}],
                "warning": "Taxa hipotética constante; sem IOF antes de 30 dias.", "source": "FalaZuki"}
        state = {"messages": [ToolMessage(content=json.dumps(data), name="simulate_cdb", tool_call_id="1")]}
        result = await present_fixed_cdb_simulation.abefore_model(state, None)
        answer = result["messages"][0].content
        for expected in ("R$ 10.000,00", "12,00%", "12 meses", "R$ 1.200,00", "R$ -210,00", "R$ 10.990,00", "FalaZuki", "dias corridos", "IOF"):
            self.assertIn(expected, answer)
        self.assertNotIn("isenção", answer)
        self.assertEqual(result["jump_to"], "end")
        data["breakdown"].append({"key": "income_tax", "value": -1, "unit": "BRL"})
        state["messages"][0] = ToolMessage(content=json.dumps(data), name="simulate_cdb", tool_call_id="1")
        result = await present_fixed_cdb_simulation.abefore_model(state, None)
        self.assertIn("Não foi possível confirmar", result["messages"][0].content)

    def test_agent_registers_tools(self):
        from investiq.agent.agent import get_agent, present_cdi_simulation

        with patch("investiq.agent.agent.get_llm", return_value="model"), patch("investiq.agent.agent.create_agent") as create:
            get_agent("checkpointer")
        self.assertIn(present_cdi_simulation, create.call_args.kwargs["middleware"])
        self.assertEqual(
            [tool.name for tool in create.call_args.kwargs["tools"]],
            [
                "get_selic_rate", "get_cdi_rate", "get_ipca", "simulate_cdb", "simulate_cdb_cdi", "simulate_cdb_contributions", "compare_investments",
                "search_investment_documents",
                "get_stock_quote", "get_us_stock_quote", "get_china_stock",
                "get_european_stock_quote",
            ],
        )


if __name__ == "__main__":
    unittest.main()
