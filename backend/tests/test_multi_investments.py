import unittest
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from investiq.tools.compare_investments import compare_investments


class MultiInvestmentTests(unittest.IsolatedAsyncioTestCase):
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
