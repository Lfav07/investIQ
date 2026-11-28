import unittest

from investiq.agent.quote_evidence_guard import (
    MISSING_QUOTE_EVIDENCE,
    is_stock_quote_request,
    missing_quote_evidence_response,
)


class QuoteEvidenceGuardTests(unittest.TestCase):
    def test_explicit_price_request_without_quote_tool_uses_conservative_fallback(self):
        question = "Qual é o preço atual da ação XYZINVALID123? Informe se não encontrar dados confiáveis."

        self.assertTrue(is_stock_quote_request(question))
        self.assertEqual(missing_quote_evidence_response(question, []), MISSING_QUOTE_EVIDENCE)
        self.assertIn("Nenhuma fonte de cotações foi consultada", MISSING_QUOTE_EVIDENCE)
        self.assertIn("não posso afirmar se o ticker existe ou não em qualquer mercado", MISSING_QUOTE_EVIDENCE)

    def test_any_market_quote_tool_counts_as_evidence_of_consultation(self):
        question = "Qual é o preço atual da ação XYZINVALID123?"

        for tool_name in ("get_stock_quote", "get_us_stock_quote", "get_china_stock", "get_european_stock_quote"):
            with self.subTest(tool_name=tool_name):
                self.assertIsNone(missing_quote_evidence_response(question, [tool_name]))

    def test_conceptual_stock_question_is_not_intercepted(self):
        question = "Quais são os riscos de investir em ações?"

        self.assertFalse(is_stock_quote_request(question))
        self.assertIsNone(missing_quote_evidence_response(question, []))


if __name__ == "__main__":
    unittest.main()
