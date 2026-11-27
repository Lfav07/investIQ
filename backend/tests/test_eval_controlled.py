"""Reproducible numeric checks for the Q08–Q10 educational examples."""
import importlib
import json
import unittest
from datetime import datetime, timezone
from decimal import Decimal, ROUND_HALF_UP, localcontext
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import httpx

sim = importlib.import_module("investiq.tools.simulate_cdb")
comparison = importlib.import_module("investiq.tools.compare_investments")
REAL_CLIENT = httpx.AsyncClient
CDI = {"indicator": "CDI", "value": 0.050788, "unit": "% ao dia", "reference_date": "2026-11-26", "source": "BCB fixture", "fetched_at": "2026-11-27T16:00:00+00:00"}


class FixedDatetime(datetime):
    @classmethod
    def now(cls, tz=None):
        return datetime(2026, 11, 27, 16, tzinfo=timezone.utc).astimezone(tz)


class ControlledEvaluation(unittest.IsolatedAsyncioTestCase):
    async def test_fixed_provider_and_date_against_decimal_reference(self):
        requests = []
        def provider(request):
            params = json.loads(request.content)
            requests.append(params)
            gross, tax, total = ((1200, 210, 10990) if params['annual_rate'] == 12 else (1511.31, 264.48, 11246.83))
            return httpx.Response(200, json={"answer": {"key": "net_total", "value": total, "unit": "BRL"}, "breakdown": [{"key": "gross_return", "value": gross, "unit": "BRL"}, {"key": "income_tax", "value": -tax, "unit": "BRL"}], "assumptions": [], "caveats": [], "currency": "BRL"})
        def client(**kwargs):
            return REAL_CLIENT(transport=httpx.MockTransport(provider))
        with patch.object(sim, 'datetime', FixedDatetime), patch.object(comparison, 'datetime', FixedDatetime), \
             patch.object(sim.httpx, 'AsyncClient', side_effect=client), \
             patch.object(sim, 'get_cdi_rate', SimpleNamespace(ainvoke=AsyncMock(return_value=CDI))), \
             patch.object(comparison, 'get_cdi_rate', SimpleNamespace(ainvoke=AsyncMock(return_value=CDI))):
            fixed = await sim.simulate_cdb.ainvoke({'principal':10000,'annual_rate':12,'months':12})
            linked = await sim.simulate_cdb_cdi.ainvoke({'principal':10000,'cdi_percent':110,'months':12})
            compared = await comparison.compare_investments.ainvoke({'principal':10000,'months':12,'investments':[{'product':'CDB','cdi_percent':110},{'product':'LCI','cdi_percent':90}]})
        with localcontext() as ctx:
            ctx.prec = 40
            cent = Decimal('0.01')
            def reference(pct, tax_rate):
                rate = Decimal('0.050788') / 100 * Decimal(pct) / 100
                gross = (Decimal(10000) * ((1 + rate) ** 252 - 1)).quantize(cent, rounding=ROUND_HALF_UP)
                tax = (gross * tax_rate).quantize(cent, rounding=ROUND_HALF_UP)
                return gross, tax, Decimal(10000) + gross - tax
            cdb = reference(110, Decimal('.175'))
            lci = reference(90, Decimal(0))
            self.assertEqual(cdb, (Decimal('1511.31'), Decimal('264.48'), Decimal('11246.83')))
            self.assertEqual(lci, (Decimal('1220.54'), Decimal('0.00'), Decimal('11220.54')))
            self.assertAlmostEqual(requests[1]['annual_rate'], float(((1+Decimal('0.050788')/100*Decimal('1.10'))**252-1)*100), places=10)
        self.assertEqual((fixed['breakdown'][0]['value'], fixed['breakdown'][1]['value'], fixed['answer']['value']), (1200,-210,10990))
        self.assertEqual((linked['breakdown'][0]['value'], linked['breakdown'][1]['value'], linked['answer']['value']), (float(cdb[0]),-float(cdb[1]),float(cdb[2])))
        self.assertEqual(compared['start_date'], '2026-11-27')
        self.assertEqual(compared['calendar_days'], 365)
        for item, expected in zip(compared['results'], (cdb,lci)):
            self.assertEqual((item['gross_return'],item['income_tax'],item['net_total']), tuple(map(float,expected)))
        self.assertEqual(compared['differences'][0]['net_return_difference'], 26.29)
