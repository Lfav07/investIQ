import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock

from langchain.messages import HumanMessage

from investiq.agent.comparison_equivalence_guard import (
    _guard_comparison_equivalence,
    user_requested_equivalence,
)
from investiq.tools.compare_investments import compare_investments


def make_request(*, message, args, name=None):
    call = {"name": name or compare_investments.name, "id": "call-1", "args": args}
    request = SimpleNamespace(tool_call=call, state={"messages": [HumanMessage(content=message)]})

    def override(**overrides):
        return SimpleNamespace(
            tool_call=overrides.get("tool_call", request.tool_call),
            state=overrides.get("state", request.state),
            override=override,
        )

    request.override = override
    return request


class EquivalenceIntentTests(unittest.TestCase):
    def test_detects_explicit_equivalence_requests(self):
        for message in (
            "Qual percentual da LCI equivale ao CDB?",
            "Mostre a LCI equivalente ao CDB de 110% do CDI.",
            "Calcule a taxa da LCI para igualar o rendimento líquido do CDB.",
        ):
            with self.subTest(message=message):
                self.assertTrue(user_requested_equivalence([HumanMessage(content=message)]))

    def test_plain_comparison_and_negated_equivalence_are_not_requests(self):
        for message in (
            "Compare R$ 10.000 em LCI 90% e CDB 110% por 12 meses.",
            "Compare os rendimentos líquidos, sem calcular equivalência.",
            "Não quero equivalência, apenas compare os dois produtos.",
        ):
            with self.subTest(message=message):
                self.assertFalse(user_requested_equivalence([HumanMessage(content=message)]))


class EquivalenceGuardMiddlewareTests(unittest.IsolatedAsyncioTestCase):
    async def test_unsolicited_equivalence_index_is_removed_without_mutation(self):
        original_args = {
            "principal": 10000,
            "months": 12,
            "investments": [{"product": "LCI", "cdi_percent": 90}, {"product": "CDB", "cdi_percent": 110}],
            "equivalent_lci_for": "1",
        }
        request = make_request(message="Compare LCI 90% e CDB 110% por 12 meses.", args=original_args)
        handler = AsyncMock(return_value="executed")

        result = await _guard_comparison_equivalence(request, handler)

        self.assertEqual(result, "executed")
        forwarded = handler.await_args.args[0]
        self.assertNotIn("equivalent_lci_for", forwarded.tool_call["args"])
        self.assertEqual(request.tool_call["args"], original_args)

    async def test_explicit_equivalence_keeps_argument_for_tool_validation(self):
        request = make_request(
            message="Qual percentual da LCI equivale ao CDB?",
            args={"equivalent_lci_for": "1"},
        )
        handler = AsyncMock(return_value="executed")

        result = await _guard_comparison_equivalence(request, handler)

        self.assertEqual(result, "executed")
        handler.assert_awaited_once_with(request)

    async def test_other_tools_are_forwarded_unchanged(self):
        request = make_request(
            message="Compare sem equivalência.",
            args={"equivalent_lci_for": "1"},
            name="some_other_tool",
        )
        handler = AsyncMock(return_value="executed")

        result = await _guard_comparison_equivalence(request, handler)

        self.assertEqual(result, "executed")
        handler.assert_awaited_once_with(request)


if __name__ == "__main__":
    unittest.main()
