"""Index the reviewed local corpus into the schema in scripts/migration.sql."""
import argparse
import hashlib
import json
import os
import re
from datetime import date
from pathlib import Path

import psycopg
from dotenv import load_dotenv
from langchain_ollama import OllamaEmbeddings
from pypdf import PdfReader

ROOT = Path(__file__).resolve().parents[2]
CORPUS = ROOT / 'data' / 'documents'
EXCLUDED = {
    'AVALIACAO-BASE.md',
    'tesouro/duvidas.md',
    'tesouro/titulos-bancarios.md',
}
PDF_PAGE_REVIEW_CONFIG = Path(__file__).with_name('pdf_page_reviews.json')
PIPELINE_VERSION = '3'
SOURCE_PIPELINE_VERSIONS = {
    # Rebuild only this source after filtering misleading glossary entries.
    'fundamentos/glossario_cidadania_financeira.pdf': '5',
}


def load_pdf_review_records(config_path=None):
    """Load page approvals and source context only when evidence is documented.

    The JSON manifest is an allowlist. Each page has its own anchor in a review
    report so an approval can be audited without treating an entire PDF as
    reviewed. A missing manifest entry means that the PDF stays excluded.
    """
    config_path = config_path or PDF_PAGE_REVIEW_CONFIG
    try:
        manifest = json.loads(Path(config_path).read_text(encoding='utf-8'))
    except (OSError, json.JSONDecodeError) as error:
        raise ValueError(f'Could not read PDF page review manifest: {config_path}') from error
    if not isinstance(manifest, dict) or manifest.get('schema_version') != 1:
        raise ValueError(f'{config_path}: unsupported PDF review manifest schema')
    reviews = manifest.get('reviews')
    if not isinstance(reviews, dict):
        raise ValueError(f'{config_path}: reviews must be an object')

    approved = {}
    for source, review in reviews.items():
        source_path = Path(source)
        if source_path.is_absolute() or '..' in source_path.parts or source_path.suffix.lower() != '.pdf':
            raise ValueError(f'{config_path}: invalid PDF source path: {source}')
        if source in EXCLUDED:
            raise ValueError(f'{config_path}: source remains explicitly excluded: {source}')
        if not isinstance(review, dict):
            raise ValueError(f'{config_path}: review for {source} must be an object')
        reviewer = review.get('reviewer')
        reviewed_on = review.get('reviewed_on')
        report = review.get('report')
        pages = review.get('pages')
        if not isinstance(reviewer, str) or not reviewer.strip():
            raise ValueError(f'{config_path}: review for {source} needs a reviewer')
        try:
            date.fromisoformat(reviewed_on)
        except (TypeError, ValueError) as error:
            raise ValueError(f'{config_path}: review for {source} needs an ISO reviewed_on date') from error
        if not isinstance(report, str) or not report.strip():
            raise ValueError(f'{config_path}: review for {source} needs a report path')
        report_path_text = report.split('#', 1)[0]
        report_path = Path(report_path_text)
        if report_path.is_absolute() or '..' in report_path.parts or report_path.parts[:2] != ('docs', 'revisoes'):
            raise ValueError(f'{config_path}: report for {source} must be under docs/revisoes')
        if not (ROOT / report_path).is_file():
            raise ValueError(f'{config_path}: review report does not exist: {report_path_text}')
        report_text = (ROOT / report_path).read_text(encoding='utf-8')
        if not isinstance(pages, dict) or not pages:
            raise ValueError(f'{config_path}: review for {source} needs approved pages')
        page_evidence = {}
        for raw_page, evidence in pages.items():
            try:
                page = int(raw_page)
            except (TypeError, ValueError) as error:
                raise ValueError(f'{config_path}: invalid page number for {source}: {raw_page}') from error
            if page < 1 or str(page) != str(raw_page):
                raise ValueError(f'{config_path}: invalid page number for {source}: {raw_page}')
            if not isinstance(evidence, str) or not evidence.strip().startswith('#'):
                raise ValueError(f'{config_path}: page {page} for {source} needs a report anchor')
            anchor = evidence.strip()[1:]
            if not re.search(rf'<a\s+id=["\']{re.escape(anchor)}["\']\s*>', report_text):
                raise ValueError(f'{config_path}: page {page} evidence anchor is missing from {report_path_text}')
            page_evidence[page] = evidence.strip()
        publication_date = review.get('publication_date')
        if publication_date is not None:
            try:
                date.fromisoformat(publication_date)
            except (TypeError, ValueError) as error:
                raise ValueError(f'{config_path}: invalid publication_date for {source}') from error
        edition = review.get('edition')
        if edition is not None and (not isinstance(edition, str) or not edition.strip()):
            raise ValueError(f'{config_path}: invalid edition for {source}')
        file_created = review.get('file_created')
        file_modified = review.get('file_modified')
        for field, value in (('file_created', file_created), ('file_modified', file_modified)):
            if value is not None:
                try:
                    date.fromisoformat(value)
                except (TypeError, ValueError) as error:
                    raise ValueError(f'{config_path}: invalid {field} for {source}') from error
        approved[source] = {
            'pages': page_evidence,
            'metadata': {
                'reviewer': reviewer.strip(),
                'reviewed_on': reviewed_on,
                'review_report': report,
                'publication_date': publication_date,
                'edition': edition,
                'file_created': file_created,
                'file_modified': file_modified,
            },
        }
    return approved


def load_pdf_page_reviews(config_path=None):
    """Return the explicit per-source page allowlist from the review manifest."""
    return {source: record['pages'] for source, record in load_pdf_review_records(config_path).items()}


def document_paths(source=None, page_reviews_by_source=None):
    reviewed_pdfs = page_reviews_by_source if page_reviews_by_source is not None else load_pdf_page_reviews()
    paths = sorted(
        path for path in CORPUS.rglob('*')
        if path.is_file()
        and path.suffix.lower() in {'.md', '.pdf'}
        and path.relative_to(CORPUS).as_posix() not in EXCLUDED
        and (path.suffix.lower() != '.pdf' or path.relative_to(CORPUS).as_posix() in reviewed_pdfs)
    )
    if source is None:
        return paths
    selected = [path for path in paths if path.relative_to(CORPUS).as_posix() == source]
    if not selected:
        raise ValueError(f'Unknown or excluded corpus source: {source}')
    return selected


def omit_misleading_net_return_entry(text):
    """Remove only the inaccurate "Rentabilidade líquida" glossary entry."""
    pattern = re.compile(
        r'^Rentabilidade líquida\s*$.*?^Ver também:.*?\bretorno\.',
        re.IGNORECASE | re.MULTILINE | re.DOTALL,
    )
    filtered, count = pattern.subn('', text, count=1)
    if count != 1:
        raise ValueError('Glossary page 60: expected misleading net return entry was not found')
    return filtered


def omit_misleading_fund_entry(text):
    """Remove only the misleading "Fundo de investimento" glossary entry."""
    pattern = re.compile(
        r'^Fundo de investimento\s*$.*?^Ver também:.*?rentabilidade\.',
        re.IGNORECASE | re.MULTILINE | re.DOTALL,
    )
    filtered, count = pattern.subn('', text, count=1)
    if count != 1:
        raise ValueError('Glossary page 34: expected misleading fund entry was not found')
    return filtered


def sections(path, page_reviews=None):
    if path.suffix.lower() == '.pdf':
        source = path.relative_to(CORPUS).as_posix()
        if page_reviews is None:
            page_reviews = load_pdf_page_reviews().get(source)
        if not page_reviews:
            raise ValueError(f'{source}: PDF has no approved pages with review evidence')
        reader = PdfReader(path)
        missing_pages = sorted(set(page_reviews) - set(range(1, len(reader.pages) + 1)))
        if missing_pages:
            raise ValueError(f'{source}: approved page(s) do not exist: {missing_pages}')
        for number, page in enumerate(reader.pages, 1):
            if number not in page_reviews:
                continue
            try:
                extracted = page.extract_text(extraction_mode='layout')
            except Exception as error:
                raise ValueError(f'{path}: page {number} extraction failed') from error
            text = extracted.strip() if isinstance(extracted, str) else ''
            text = re.sub(r'(?im)^\s*\d+\s*\n\s*GLOSSÁRIO SIMPLIFICADO DE TERMOS FINANCEIROS\s*\n', '', text).strip()
            if path.relative_to(CORPUS).as_posix() == 'fundamentos/glossario_cidadania_financeira.pdf' and number == 60:
                text = omit_misleading_net_return_entry(text).strip()
            if path.relative_to(CORPUS).as_posix() == 'fundamentos/glossario_cidadania_financeira.pdf' and number == 34:
                text = omit_misleading_fund_entry(text).strip()
            if "\ufffd" in text or len(text) < 30:
                raise ValueError(f'{path}: page {number} has insufficient extracted text')
            yield {'page': number}, text
    else:
        text = path.read_text(encoding='utf-8-sig')
        parts = re.split(r'(?m)^(?=#{1,6}\s)', text)
        for part in parts:
            part = part.strip()
            if part:
                heading = re.match(r'#{1,6}\s+(.+)', part)
                yield {'section': heading.group(1).strip() if heading else None}, part


def chunks(path, source, page_reviews=None):
    result = []
    for location, text in sections(path, page_reviews=page_reviews):
        # Preserve page/heading boundaries while limiting embedding input size.
        paragraphs = re.split(r'\n\s*\n', text)
        current = ''
        for paragraph in paragraphs:
            for start in range(0, len(paragraph), 1200):
                piece = paragraph[start:start + 1200].strip()
                if not piece:
                    continue
                if current and len(current) + len(piece) + 2 > 1200:
                    result.append((location, current))
                    current = ''
                current = (current + '\n\n' + piece).strip()
        if current:
            result.append((location, current))
    if not result:
        raise ValueError(f'{source}: no text extracted')
    return result


def chunk_metadata(source, position, location, model, source_metadata=None):
    """Build metadata while retaining original source and page provenance."""
    metadata = {'source': source, 'chunk_id': f'{source}#{position}', 'embedding_model': model, **location}
    if source_metadata:
        metadata.update(source_metadata)
    return metadata


def source_fingerprint(path, model, page_reviews=None, source_metadata=None):
    source = path.relative_to(CORPUS).as_posix()
    pipeline_version = SOURCE_PIPELINE_VERSIONS.get(source, PIPELINE_VERSION)
    material = path.read_bytes() + f'\0{model}\0{pipeline_version}'.encode()
    if path.suffix.lower() == '.pdf':
        review_selection = json.dumps({
            'pages': page_reviews or {},
            'metadata': source_metadata or {},
        }, sort_keys=True, ensure_ascii=False)
        material += b'\0pdf-page-selection\0' + review_selection.encode()
    return hashlib.sha256(material).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', help='index only this corpus-relative source path')
    args = parser.parse_args()
    load_dotenv(ROOT / '.env')
    model = os.environ.get('EMBEDDING_MODEL', 'nomic-embed-text')
    embedder = OllamaEmbeddings(model=model, base_url=os.environ.get('OLLAMA_BASE_URL', 'http://localhost:11434'))
    uri = os.environ.get('DB_URI', 'postgresql://postgres:postgres@localhost:5433/langgraph')
    review_records = load_pdf_review_records()
    page_reviews_by_source = {source: record['pages'] for source, record in review_records.items()}
    paths = document_paths(args.source, page_reviews_by_source)
    with psycopg.connect(uri) as conn:
        for path in paths:
            source = path.relative_to(CORPUS).as_posix()
            page_reviews = page_reviews_by_source.get(source)
            source_metadata = review_records.get(source, {}).get('metadata')
            digest = source_fingerprint(path, model, page_reviews, source_metadata)
            with conn.transaction():
                # Serialize concurrent replacements of the same source.
                row = conn.execute('INSERT INTO rag.documents (source, fingerprint) VALUES (%s, %s) ON CONFLICT (source) DO UPDATE SET source = EXCLUDED.source RETURNING id, fingerprint', (source, digest)).fetchone()
                document_id, old_digest = row
                exists = conn.execute('SELECT 1 FROM rag.chunks WHERE document_id = %s LIMIT 1', (document_id,)).fetchone()
                if old_digest == digest and exists:
                    print(f'Unchanged: {source}')
                    continue
                pieces = chunks(path, source, page_reviews=page_reviews)
                inputs = [('search_document: ' + content) if model.split(':')[0] in {'nomic-embed-text', 'nomic-embed-text-v2-moe'} else content for _, content in pieces]
                vectors = embedder.embed_documents(inputs)
                if len(vectors) != len(pieces) or any(len(v) != 768 for v in vectors):
                    raise ValueError(f'{source}: embedding model must return one 768-dimensional vector per chunk')
                conn.execute('DELETE FROM rag.chunks WHERE document_id = %s', (document_id,))
                for position, ((location, content), vector) in enumerate(zip(pieces, vectors, strict=True)):
                    metadata = chunk_metadata(
                        source,
                        position,
                        location,
                        model,
                        source_metadata,
                    )
                    conn.execute('INSERT INTO rag.chunks (document_id, position, content, metadata, embedding) VALUES (%s, %s, %s, %s::jsonb, %s::public.vector)', (document_id, position, content, json.dumps(metadata, ensure_ascii=False), '[' + ','.join(map(str, vector)) + ']'))
                conn.execute('UPDATE rag.documents SET fingerprint = %s WHERE id = %s', (digest, document_id))
                print(f'Indexed {source}: {len(pieces)} chunks')


if __name__ == '__main__':
    main()


