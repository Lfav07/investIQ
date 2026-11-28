import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts import ingest


class FakePage:
    def __init__(self, text):
        self.text = text
        self.extracted = False

    def extract_text(self, extraction_mode):
        self.extracted = True
        return self.text


class FakeReader:
    def __init__(self, pages):
        self.pages = pages


class PdfPageReviewTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.corpus = self.root / 'data' / 'documents'
        self.source = 'fundamentos/guia.pdf'
        self.pdf = self.corpus / self.source
        self.pdf.parent.mkdir(parents=True)
        self.pdf.write_bytes(b'fixture')
        self.report = self.root / 'docs' / 'revisoes' / 'guia.md'
        self.report.parent.mkdir(parents=True)
        self.report.write_text('# Revisão\n\n<a id="page-2"></a>\n## Página 2\nAprovada.\n', encoding='utf-8')
        self.config = self.root / 'pdf_page_reviews.json'
        self.write_manifest({})
        self.patches = [
            patch.object(ingest, 'ROOT', self.root),
            patch.object(ingest, 'CORPUS', self.corpus),
            patch.object(ingest, 'PDF_PAGE_REVIEW_CONFIG', self.config),
        ]
        for patcher in self.patches:
            patcher.start()

    def tearDown(self):
        for patcher in reversed(self.patches):
            patcher.stop()
        self.temp.cleanup()

    def write_manifest(self, pages):
        self.config.parent.mkdir(parents=True, exist_ok=True)
        anchors = '\n'.join(f'<a id="page-{page}"></a>' for page in pages)
        self.report.write_text(f'# Revisão\n\n{anchors}\n', encoding='utf-8')
        self.config.write_text(json.dumps({
            'schema_version': 1,
            'reviews': {
                self.source: {
                    'reviewer': 'Equipe de revisão',
                    'reviewed_on': '2026-11-27',
                    'report': 'docs/revisoes/guia.md',
                    'pages': pages,
                },
            } if pages else {},
        }), encoding='utf-8')

    def approve(self, *pages):
        self.write_manifest({str(page): f'#page-{page}' for page in pages})

    def test_no_manifest_approval_keeps_pdf_excluded(self):
        self.assertEqual(ingest.document_paths(), [])
        with self.assertRaisesRegex(ValueError, 'no approved pages'):
            list(ingest.sections(self.pdf))

    def test_manifest_is_per_file_and_requires_a_real_review_report(self):
        self.approve(2)
        self.assertEqual(ingest.load_pdf_page_reviews(), {self.source: {2: '#page-2'}})
        self.assertEqual(ingest.document_paths(), [self.pdf])

        self.report.unlink()
        with self.assertRaisesRegex(ValueError, 'report does not exist'):
            ingest.document_paths()

    def test_unapproved_empty_pages_are_not_extracted_or_treated_as_approved(self):
        self.approve(2)
        pages = [FakePage(''), FakePage('Página dois revisada e aprovada com texto suficiente.')]
        with patch.object(ingest, 'PdfReader', return_value=FakeReader(pages)):
            extracted = list(ingest.sections(self.pdf))

        self.assertEqual(extracted, [({'page': 2}, 'Página dois revisada e aprovada com texto suficiente.')])
        self.assertFalse(pages[0].extracted)
        self.assertTrue(pages[1].extracted)

    def test_approved_empty_page_fails_instead_of_being_silently_dropped(self):
        self.approve(1)
        with patch.object(ingest, 'PdfReader', return_value=FakeReader([FakePage('')])):
            with self.assertRaisesRegex(ValueError, 'page 1 has insufficient extracted text'):
                list(ingest.sections(self.pdf))

    def test_glossary_page_60_filtering_remains_applied_after_selection(self):
        glossary_source = 'fundamentos/glossario_cidadania_financeira.pdf'
        glossary = self.corpus / glossary_source
        glossary.parent.mkdir(parents=True, exist_ok=True)
        glossary.write_bytes(b'fixture')
        page_text = (
            'GLOSSÁRIO SIMPLIFICADO DE TERMOS FINANCEIROS\n'
            'Rentabilidade bruta\nretorno antes dos impostos\n'
            'Rentabilidade líquida\npercentual do valor que efetivamente sobra no bolso\n'
            'Ver também: retorno.\n'
        )
        pages = [FakePage('') for _ in range(59)] + [FakePage(page_text)]
        with patch.object(ingest, 'PdfReader', return_value=FakeReader(pages)):
            extracted = list(ingest.sections(glossary, page_reviews={60: '#page-60'}))

        self.assertEqual(len(extracted), 1)
        self.assertEqual(extracted[0][0], {'page': 60})
        self.assertIn('Rentabilidade bruta', extracted[0][1])
        self.assertNotIn('Rentabilidade líquida', extracted[0][1])
        self.assertFalse(any(page.extracted for page in pages[:59]))

    def test_glossary_page_34_filter_removes_only_misleading_fund_entry(self):
        glossary_source = 'fundamentos/glossario_cidadania_financeira.pdf'
        glossary = self.corpus / glossary_source
        glossary.parent.mkdir(parents=True, exist_ok=True)
        glossary.write_bytes(b'fixture')
        page_text = (
            'Fundo de investimento\n'
            'É um tipo de investimento que junta dinheiro para aplicações que alguém sozinho dificilmente teria.\n'
            'Exemplo de uso: investir em fundos.\n'
            'Ver também: aplicação, investimento, poupança, taxa de administração, rentabilidade.\n\n'
            'Fundo de reserva (no consórcio)\n'
            'É a soma dos valores pagos pelos consorciados.\n'
            'Ver também: consórcio, contribuição.\n\n'
            'Fundo Garantidor de Créditos (FGC)\n'
            'O FGC protege determinados depósitos e investimentos cobertos.\n'
            'Ver também: FGCoop.\n'
        )
        pages = [FakePage('') for _ in range(33)] + [FakePage(page_text)]
        with patch.object(ingest, 'PdfReader', return_value=FakeReader(pages)):
            extracted = list(ingest.sections(glossary, page_reviews={34: '#page-34'}))

        self.assertEqual(len(extracted), 1)
        self.assertEqual(extracted[0][0], {'page': 34})
        self.assertNotIn('Fundo de investimento', extracted[0][1])
        self.assertNotIn('dificilmente teria', extracted[0][1])
        self.assertIn('Fundo de reserva (no consórcio)', extracted[0][1])
        self.assertIn('Fundo Garantidor de Créditos (FGC)', extracted[0][1])
        self.assertIn('FGCoop', extracted[0][1])
        self.assertFalse(any(page.extracted for page in pages[:33]))

    def test_chunk_limit_and_source_page_provenance(self):
        self.approve(2)
        text = ('A' * 1195) + '\n\n' + ('B' * 1300)
        with patch.object(ingest, 'PdfReader', return_value=FakeReader([FakePage(''), FakePage(text)])):
            pieces = ingest.chunks(self.pdf, self.source)

        self.assertTrue(pieces)
        self.assertTrue(all(len(content) <= 1200 for _, content in pieces))
        self.assertTrue(all(location == {'page': 2} for location, _ in pieces))
        metadata = ingest.chunk_metadata(self.source, 0, pieces[0][0], 'embedding-fixture')
        self.assertEqual(metadata, {
            'source': self.source,
            'chunk_id': f'{self.source}#0',
            'embedding_model': 'embedding-fixture',
            'page': 2,
        })

    def test_review_manifest_rejects_a_page_without_an_anchor(self):
        self.write_manifest({'2': 'reviewed, but no report anchor'})
        with self.assertRaisesRegex(ValueError, 'needs a report anchor'):
            ingest.document_paths()

    def test_review_manifest_requires_each_anchor_to_exist_in_report(self):
        self.approve(2)
        self.report.write_text('# Review report without page anchors\n', encoding='utf-8')
        with self.assertRaisesRegex(ValueError, 'evidence anchor is missing'):
            ingest.document_paths()

    def test_page_selection_changes_the_document_fingerprint(self):
        page_two = ingest.source_fingerprint(self.pdf, 'embedding-fixture', {2: '#page-2'})
        page_three = ingest.source_fingerprint(self.pdf, 'embedding-fixture', {3: '#page-3'})
        edition_one = ingest.source_fingerprint(
            self.pdf,
            'embedding-fixture',
            {2: '#page-2'},
            {'edition': '1ª edição'},
        )
        edition_two = ingest.source_fingerprint(
            self.pdf,
            'embedding-fixture',
            {2: '#page-2'},
            {'edition': '2ª edição'},
        )

        self.assertNotEqual(page_two, page_three)
        self.assertNotEqual(edition_one, edition_two)

    def test_reviewed_pdf_pages_are_selected(self):
        repo_root = Path(__file__).resolve().parents[2]
        corpus = repo_root / 'data' / 'documents'
        source = 'fundamentos/glossario_cidadania_financeira.pdf'
        config = repo_root / 'backend' / 'scripts' / 'pdf_page_reviews.json'
        with (
            patch.object(ingest, 'ROOT', repo_root),
            patch.object(ingest, 'CORPUS', corpus),
            patch.object(ingest, 'PDF_PAGE_REVIEW_CONFIG', config),
        ):
            records = ingest.load_pdf_review_records()
            selected = ingest.document_paths()
            glossary = corpus / source
            extracted = list(ingest.sections(glossary))

        self.assertEqual(set(records[source]['pages']), set(range(9, 72)))
        self.assertEqual([location['page'] for location, _ in extracted], list(range(9, 72)))
        selected_pdfs = {path.relative_to(corpus).as_posix() for path in selected if path.suffix.lower() == '.pdf'}
        susep = 'previdencia/susep-previdencia-complementar.pdf'
        self.assertEqual(selected_pdfs, {
            source, susep,
            'acoes/cvm-caderno-bdr.pdf',
            'fundos/cvm-caderno-fundos-investimento.pdf',
            'derivativos/cvm-caderno-derivativos.pdf',
        })
        self.assertEqual(set(records[susep]['pages']), {21})
        self.assertEqual(set(records['acoes/cvm-caderno-bdr.pdf']['pages']),
                         {9, 10, 13, 20, 29, 30, 34, 35, 39, 40, 41, 42, 43})
        self.assertEqual(set(records['fundos/cvm-caderno-fundos-investimento.pdf']['pages']),
                         {12, 30, 42, 43, 51})
        self.assertEqual(set(records['derivativos/cvm-caderno-derivativos.pdf']['pages']),
                         {8, 16, 20, 25, 26, 27, 28, 29, 62, 74})
        self.assertEqual(records[source]['metadata'], {
            'reviewer': 'Equipe InvestIQ',
            'reviewed_on': '2026-11-27',
            'review_report': 'docs/revisoes/glossario-cidadania-financeira.md',
            'publication_date': None,
            'edition': None,
            'file_created': '2026-05-11',
            'file_modified': '2026-05-25',
        })

        metadata = ingest.chunk_metadata(
            source,
            0,
            {'page': 9},
            'embedding-fixture',
            records[source]['metadata'],
        )
        self.assertEqual(metadata['reviewed_on'], '2026-11-27')
        self.assertEqual(metadata['publication_date'], None)
        self.assertEqual(metadata['edition'], None)
        self.assertEqual(metadata['file_created'], '2026-05-11')
        self.assertEqual(metadata['file_modified'], '2026-05-25')


if __name__ == '__main__':
    unittest.main()
