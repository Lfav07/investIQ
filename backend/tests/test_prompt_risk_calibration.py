import unittest

from investiq.agent.agent import SYSTEM_PROMPT


class RiskCalibrationPromptTests(unittest.TestCase):
    def test_return_target_requests_get_a_brief_refusal_without_unfounded_risk_claims(self):
        self.assertIn("meta de retorno em", SYSTEM_PROMPT)
        self.assertIn("recuse de forma breve", SYSTEM_PROMPT)
        self.assertIn("não estejam fundamentados nas fontes consultadas", SYSTEM_PROMPT)

    def test_risk_language_distinguishes_loss_types_and_requires_evidence(self):
        self.assertIn("não confunda oscilação ou perda parcial com perda total", SYSTEM_PROMPT)
        self.assertIn("sem fonte e mecanismo aplicáveis", SYSTEM_PROMPT)
        self.assertIn("Não afirme probabilidade, frequência ou iminência de perdas sem evidência explícita.", SYSTEM_PROMPT)

    def test_cdi_decline_is_distinguished_from_nominal_and_real_loss(self):
        self.assertIn("uma queda do CDI reduz a remuneração", SYSTEM_PROMPT)
        self.assertIn("não reduz o principal nominal nem desfaz rendimentos já", SYSTEM_PROMPT)
        self.assertIn("perda de poder de compra se", SYSTEM_PROMPT)
        self.assertIn("Não chame CDB genericamente de baixo risco", SYSTEM_PROMPT)
        self.assertIn("condições contratuais específicas", SYSTEM_PROMPT)


if __name__ == "__main__":
    unittest.main()
