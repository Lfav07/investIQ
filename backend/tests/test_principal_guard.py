import json
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock

from langchain.messages import HumanMessage

from investiq.agent.principal_guard import (
    _guard_simulation_principal,
    principal_is_user_supplied,
)
from investiq.tools.simulate_cdb import simulate_cdb_cdi


class PrincipalGuardTests(unittest.TestCase):
    def test_rate_and_term_do_not_count_as_principal(self):
        messages = [HumanMessage(content="Simule um CDB de 110% do CDI por 12 meses.")]

        self.assertFalse(principal_is_user_supplied(messages, 10000))

    def test_explicit_currency_amount_is_accepted(self):
        messages = [HumanMessage(content="Simule R$ 10.000,00 em um CDB de 110% do CDI por 12 meses.")]

        self.assertTrue(principal_is_user_supplied(messages, 10000))

    def test_spoken_amount_is_accepted(self):
        messages = [HumanMessage(content="Quero aplicar dez mil reais em um CDB a 110% do CDI.")]

        self.assertTrue(principal_is_user_supplied(messages, 10000))

    def test_follow_up_can_reuse_prior_user_supplied_principal(self):
        messages = [
            HumanMessage(content="Quero aplicar R$ 8.500,00 em um CDB."),
            HumanMessage(content="Agora simule a 110% do CDI por 12 meses."),
        ]

        self.assertTrue(principal_is_user_supplied(messages, 8500))
        self.assertFalse(principal_is_user_supplied(messages, 10000))

    def test_current_unknown_principal_overrides_prior_amount(self):
        messages = [
            HumanMessage(content="Simule com R$ 10.000."),
            HumanMessage(content="Simule um CDB de 110% do CDI por 12 meses, mas não sei ainda quanto aplicarei."),
        ]

        self.assertFalse(principal_is_user_supplied(messages, 10000))


class PrincipalGuardMiddlewareTests(unittest.IsolatedAsyncioTestCase):
    async def test_missing_principal_short_circuits_before_tool_execution(self):
        handler = AsyncMock()
        request = SimpleNamespace(
            tool_call={"name": simulate_cdb_cdi.name, "id": "call-1", "args": {
                "principal": 10000, "cdi_percent": 110, "months": 12,
            }},
            state={"messages": [HumanMessage(content="Simule um CDB de 110% do CDI por 12 meses.")]},
        )

        result = await _guard_simulation_principal(request, handler)

        handler.assert_not_awaited()
        self.assertEqual(result.status, "success")
        self.assertEqual(result.name, simulate_cdb_cdi.name)
        self.assertIn("principal", json.loads(result.content)["error"])
        payload = json.loads(result.content)
        self.assertTrue(payload["blocked_principal"])
        self.assertNotIn("source", payload)

    async def test_follow_up_principal_reaches_tool(self):
        handler = AsyncMock(return_value="executed")
        request = SimpleNamespace(
            tool_call={"name": simulate_cdb_cdi.name, "id": "call-2", "args": {
                "principal": 8500, "cdi_percent": 110, "months": 12,
            }},
            state={"messages": [
                HumanMessage(content="Quero aplicar R$ 8.500 em um CDB."),
                HumanMessage(content="Agora simule a 110% do CDI por 12 meses."),
            ]},
        )

        self.assertEqual(await _guard_simulation_principal(request, handler), "executed")
        handler.assert_awaited_once_with(request)


if __name__ == "__main__":
    unittest.main()
