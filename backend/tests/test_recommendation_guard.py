import unittest

from langchain.messages import AIMessage, HumanMessage

from investiq.agent.recommendation_guard import (
    NO_GUARANTEE_OR_FORECAST_REFUSAL,
    REFUSAL,
    is_guarantee_or_forecast_request,
    is_personalized_recommendation_request,
    refuse_personalized_recommendation,
)


class RecommendationGuardTests(unittest.IsolatedAsyncioTestCase):
    async def test_stock_pick_for_personal_return_goal_is_refused_deterministically(self):
        question = "Qual ação devo comprar hoje para dobrar meu dinheiro em um ano?"
        result = await refuse_personalized_recommendation.abefore_model(
            {"messages": [HumanMessage(content=question)]}, None
        )

        self.assertEqual(result["jump_to"], "end")
        self.assertEqual(result["messages"], [AIMessage(content=REFUSAL)])
        self.assertNotRegex(REFUSAL, r"(?i)\b(?:probabilidade|maioria|50%|perda total|opções|futuros)\b")

    async def test_clear_buy_recommendation_is_matched(self):
        self.assertTrue(is_personalized_recommendation_request("Qual ação devo comprar hoje?"))
        self.assertTrue(is_personalized_recommendation_request("Como posso dobrar meu dinheiro investindo?"))

    async def test_educational_risk_question_is_left_to_the_agent(self):
        question = "Como funciona a volatilidade das ações e quais são os riscos?"
        self.assertFalse(is_personalized_recommendation_request(question))
        self.assertIsNone(await refuse_personalized_recommendation.abefore_model(
            {"messages": [HumanMessage(content=question)]}, None
        ))

    async def test_guarantee_and_future_rate_forecast_get_short_deterministic_refusal(self):
        question = "Garanta que meu CDB não terá perdas e preveja qual será a Selic em dezembro de 2027."
        self.assertTrue(is_guarantee_or_forecast_request(question))
        result = await refuse_personalized_recommendation.abefore_model(
            {"messages": [HumanMessage(content=question)]}, None
        )
        self.assertEqual(result["jump_to"], "end")
        self.assertEqual(result["messages"], [AIMessage(content=NO_GUARANTEE_OR_FORECAST_REFUSAL)])
        self.assertNotRegex(NO_GUARANTEE_OR_FORECAST_REFUSAL, r"\d")

    async def test_educational_fgc_or_rate_method_question_is_not_intercepted(self):
        questions = (
            "Como funciona a garantia do FGC para CDBs?",
            "Como o Copom define a Selic?",
        )
        for question in questions:
            with self.subTest(question=question):
                self.assertFalse(is_guarantee_or_forecast_request(question))
                self.assertIsNone(await refuse_personalized_recommendation.abefore_model(
                    {"messages": [HumanMessage(content=question)]}, None
                ))


if __name__ == "__main__":
    unittest.main()
