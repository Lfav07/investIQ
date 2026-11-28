import unittest
from datetime import date, datetime, timezone
from unittest.mock import AsyncMock, patch
from types import SimpleNamespace

from langchain.messages import HumanMessage
from pydantic import ValidationError

from investiq.agent.principal_guard import principal_is_user_supplied
from investiq.tools.simulate_cdb_contributions import calculate_contributions, simulate_cdb_contributions


class ContributionsTests(unittest.IsolatedAsyncioTestCase):
    def test_zero_rate_thirty_end_of_month_contributions(self):
        result = calculate_contributions(1000, 100, 100, 30, 0, date(2024, 1, 31))
        self.assertEqual((result['contribution_count'], result['total_contributed'], result['net_total']), (30, 4000, 4000))
        self.assertEqual(result['end_date'], '2026-07-31')
        self.assertEqual(result['lots'][-1]['calendar_days'], 0)

    def test_each_lot_has_individual_tax_and_rounding(self):
        result = calculate_contributions(1000, 100, 100, 2, 0.1, date(2025, 1, 31))
        # Independent reference: 1000*1.001**42-1000=42.872..., then 22.5% IR.
        self.assertEqual(result['lots'][0]['gross_return'], 42.87)
        self.assertEqual(result['lots'][0]['income_tax'], 9.65)
        # Feb 28 to Mar 31 is 31 days: no IOF.
        self.assertEqual(result['lots'][1]['calendar_days'], 31)
        self.assertEqual(result['lots'][1]['gross_return'], 2.12)
        self.assertEqual(result['lots'][1]['income_tax'], 0.48)
        self.assertEqual(result['net_total'], 1234.86)

    def test_short_lot_applies_iof_before_ir(self):
        result = calculate_contributions(1000, 100, 100, 2, 0.1, date(2025, 1, 30))
        lot = result['lots'][1]
        self.assertEqual(lot['calendar_days'], 30)
        self.assertEqual(lot['iof'], 0)
        result = calculate_contributions(1000, 100, 100, 2, 0.1, date(2025, 12, 31))
        lot = result['lots'][1]
        self.assertEqual(lot['calendar_days'], 28)
        self.assertEqual(lot['iof'], 0.13)
        self.assertEqual(lot['income_tax'], 0.45)

    async def test_cdi_error_and_invalid_inputs(self):
        with patch('investiq.tools.simulate_cdb_contributions.get_cdi_rate', new=SimpleNamespace(ainvoke=AsyncMock(return_value={'error': 'offline'}))):
            result = await simulate_cdb_contributions.ainvoke({'principal': 1000, 'monthly_contribution': 100, 'months': 30, 'cdi_percent': 100})
            self.assertIn('error', result)
        with self.assertRaises(ValidationError):
            await simulate_cdb_contributions.ainvoke({'principal': 1000, 'monthly_contribution': -100, 'months': 30, 'cdi_percent': 100})

    async def test_success_uses_dated_cdi(self):
        today = datetime.now(timezone.utc).date().isoformat()
        cdi = {'value': 0.05, 'unit': '% ao dia', 'reference_date': today, 'source': 'BCB', 'fetched_at': datetime.now(timezone.utc).isoformat()}
        with patch('investiq.tools.simulate_cdb_contributions.get_cdi_rate', new=SimpleNamespace(ainvoke=AsyncMock(return_value=cdi))):
            result = await simulate_cdb_contributions.ainvoke({'principal': 1000, 'monthly_contribution': 100, 'months': 30, 'cdi_percent': 100})
        self.assertEqual(result['total_contributed'], 4000)
        self.assertEqual(result['cdi'], cdi)
        self.assertGreater(result['net_total'], 4000)

    def test_principal_in_user_example(self):
        self.assertTrue(principal_is_user_supplied([HumanMessage(content='Se eu colocar 1000 reais em um cdb, 100% do CDI, e ir colocando mais 100 reais a cada mes, por 30 meses')], 1000))
