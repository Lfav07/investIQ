import unittest
import json
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from investiq.tools.compare_investments import compare_investments
from investiq.agent.agent import present_investment_comparison
from langchain.messages import ToolMessage


class MultiInvestmentTests(unittest.IsolatedAsyncioTestCase):
    async def test_q10_values_and_presentation(self):
        today = datetime.now(timezone(timedelta(hours=-3))).date().isoformat()
        cdi = {"value": 0.050788, "unit": "% ao dia", "reference_date": today,
               "source": "BCB", "fetched_at": "2026-11-27T16:21:02+00:00"}
        args = {"principal": 10000, "months": 12, "investments": [
            {"product": "CDB", "cdi_percent": 110}, {"product": "LCI", "cdi_percent": 90}]}
        with patch("investiq.tools.compare_investments.get_cdi_rate", SimpleNamespace(ainvoke=AsyncMock(return_value=cdi))):
            data = await compare_investments.ainvoke(args)
        self.assertEqual([(x["gross_return"], x["income_tax"], x["net_return"], x["net_total"]) for x in data["results"]],
                         [(1511.31, 264.48, 1246.83, 11246.83), (1220.54, 0.0, 1220.54, 11220.54)])
        self.assertEqual(data["differences"][0]["net_return_difference"], 26.29)
        message = ToolMessage(content=json.dumps(data), name="compare_investments", tool_call_id="1")
        result = await present_investment_comparison.abefore_model({"messages": [message]}, None)
        answer = result["messages"][0].content
        for expected in ("17,50% sobre o rendimento", "R$ 1.246,83", "R$ 11.220,54", "R$ 26,29", "252", "BCB", "constante"):
            self.assertIn(expected, answer)
        self.assertNotIn("inferiores a 30 dias", answer)

    async def test_three_products_differences_and_compound_equivalence(self):
        today = datetime.now(timezone(timedelta(hours=-3))).date().isoformat()
        cdi = {"value": 0.050788, "unit": "% ao dia", "reference_date": today, "source": "BCB", "fetched_at": "now"}
        args = {"principal": 15000, "months": 24, "investments": [
            {"product": "CDB", "cdi_percent": 100}, {"product": "CDB", "cdi_percent": 115},
            {"product": "LCI", "cdi_percent": 95}], "equivalent_lci_for": 2}
        with patch("investiq.tools.compare_investments.get_cdi_rate", SimpleNamespace(ainvoke=AsyncMock(return_value=cdi))):
            result = await compare_investments.ainvoke(args)
        self.assertEqual(len(result["results"]), 3)
        self.assertEqual(len(result["differences"]), 3)
        cdb = result["results"][1]
        self.assertEqual(cdb["gross_return"], 5132.42)
        self.assertEqual(cdb["income_tax"], 769.86)
        self.assertAlmostEqual(result["results"][0]["annual_rate_percent"], ((1 + 0.050788 / 100) ** 252 - 1) * 100)
        equivalent = result["equivalent_lci"]["lci_cdi_percent"]
        lci_net = 15000 * ((1 + 0.050788 / 100 * equivalent / 100) ** 504 - 1)
        self.assertAlmostEqual(lci_net, cdb["net_return"], delta=0.02)
        self.assertNotAlmostEqual(equivalent, 115 * .85, places=2)

    async def test_failure_and_invalid_reference_do_not_produce_results(self):
        args = {"principal": 10000, "months": 24, "investments": [
            {"product": "CDB", "cdi_percent": 100}, {"product": "LCI", "cdi_percent": 90}]}
        for cdi in ({"error": "unavailable"}, {"value": 0.05, "unit": "% ao dia", "reference_date": "2000-01-01"}):
            with patch("investiq.tools.compare_investments.get_cdi_rate", SimpleNamespace(ainvoke=AsyncMock(return_value=cdi))):
                result = await compare_investments.ainvoke(args)
            self.assertIn("error", result)
            self.assertNotIn("results", result)
        result = await compare_investments.ainvoke({**args, "equivalent_lci_for": 2})
        self.assertIn("error", result)
