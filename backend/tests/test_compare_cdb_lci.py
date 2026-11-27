import json
import unittest
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from langchain.messages import ToolMessage
from investiq.agent.agent import present_cdb_lci_comparison
from investiq.tools.compare_cdb_lci import compare_cdb_lci, _end_date, _income_tax_rate
from datetime import date
from decimal import Decimal


class ComparisonTests(unittest.IsolatedAsyncioTestCase):
    async def test_comparison_and_presentation(self):
        today = datetime.now(timezone(timedelta(hours=-3))).date()
        cdi = {"value": 0.050788, "unit": "% ao dia", "reference_date": today.isoformat(),
               "source": "BCB", "fetched_at": "2026-11-27T11:51:07.030683+00:00"}
        with patch("investiq.tools.compare_cdb_lci.get_cdi_rate", SimpleNamespace(ainvoke=AsyncMock(return_value=cdi))):
            data = await compare_cdb_lci.ainvoke({"principal": 25000, "months": 24, "cdb_cdi_percent": 115, "lci_cdi_percent": 90})
        self.assertEqual(data["business_days_assumed"], 504)
        self.assertEqual(data["cdb_ir_percent"], 15)
        self.assertEqual(data["results"]["cdb"]["gross_return"], 8554.04)
        self.assertEqual(data["results"]["cdb"]["income_tax"], 1283.11)
        self.assertEqual(data["results"]["lci"]["gross_return"], 6475.13)
        self.assertEqual(data["results"]["lci"]["income_tax"], 0)
        self.assertEqual(data["results"]["cdb"]["net_return"], round(data["results"]["cdb"]["gross_return"] - data["results"]["cdb"]["income_tax"], 2))
        message = ToolMessage(content=json.dumps(data), name="compare_cdb_lci", tool_call_id="1")
        output = await present_cdb_lci_comparison.abefore_model({"messages": [message]}, None)
        text = output["messages"][0].content
        self.assertEqual(output["jump_to"], "end")
        for part in ("CDB", "LCI", "Rendimento bruto", "Rendimento líquido", "FGC", "BCB", "15,00%"):
            self.assertIn(part, text)
        self.assertIn("Coleta: 27/11/2026 às 08:51 (UTC-3)", text)
        self.assertNotIn("2026-11-27T", text)
        self.assertNotIn("| Produto", text)

    async def test_stale_and_failed_cdi_stop_comparison(self):
        for cdi in ({"error": "indisponível"}, {"value": 0.05, "unit": "% ao dia", "reference_date": "2000-01-01"}):
            with patch("investiq.tools.compare_cdb_lci.get_cdi_rate", SimpleNamespace(ainvoke=AsyncMock(return_value=cdi))):
                data = await compare_cdb_lci.ainvoke({"principal": 25000, "months": 24, "cdb_cdi_percent": 115, "lci_cdi_percent": 90})
            self.assertIn("error", data)
            self.assertNotIn("results", data)

    def test_month_end_dates(self):
        self.assertEqual(_end_date(date(2024, 2, 29), 24), date(2026, 2, 28))

    def test_tax_bracket_boundaries(self):
        for days, expected in ((180, "0.225"), (181, "0.20"), (360, "0.20"),
                               (361, "0.175"), (720, "0.175"), (721, "0.15")):
            self.assertEqual(_income_tax_rate(days), Decimal(expected))
