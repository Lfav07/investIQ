import unittest

from investiq.rag.retrieval import SEARCH_EXCLUDED_SOURCES, SEARCH_SQL


class RetrievalSourceQuarantineTests(unittest.TestCase):
    def test_only_known_sources_are_quarantined(self):
        self.assertEqual(
            SEARCH_EXCLUDED_SOURCES,
            (
                "tesouro/titulos-bancarios.md",
                "fundamentos/cvm-por-que-investir-inflacao.md",
            ),
        )
        self.assertIn("metadata->>'source' <> ALL(%s)", SEARCH_SQL)

    def test_other_corpus_sources_remain_eligible(self):
        allowed_sources = {
            "fundamentos/glossario_cidadania_financeira.pdf",
            "fundamentos/retorno-nominal-liquido-real.md",
            "riscos/risco-liquidez-diversificacao.md",
        }
        self.assertTrue(allowed_sources.isdisjoint(SEARCH_EXCLUDED_SOURCES))
        self.assertIn("FROM rag.chunks", SEARCH_SQL)
        self.assertIn("WHERE metadata->>'embedding_model' = %s", SEARCH_SQL)


if __name__ == "__main__":
    unittest.main()
