"""Index the reviewed local corpus into the schema in scripts/migration.sql."""
import hashlib
import json
import os
import re
from pathlib import Path

import psycopg
from dotenv import load_dotenv
from langchain_ollama import OllamaEmbeddings
from pypdf import PdfReader

ROOT = Path(__file__).resolve().parents[2]
CORPUS = ROOT / 'data' / 'documents'
EXCLUDED = {'AVALIACAO-BASE.md', 'tesouro/duvidas.md', 'tesouro/titulos-bancarios.md'}
PIPELINE_VERSION = '3'


def sections(path):
    if path.suffix.lower() == '.pdf':
        reader = PdfReader(path)
        for number, page in enumerate(reader.pages, 1):
            # This reviewed glossary has a cover, contents and a graphical back cover.
            if path.relative_to(CORPUS).as_posix() == 'fundamentos/glossario_cidadania_financeira.pdf' and (number <= 8 or number == 72):
                continue
            text = page.extract_text(extraction_mode='layout').strip()
            text = re.sub(r'(?im)^\s*\d+\s*\n\s*GLOSSÁRIO SIMPLIFICADO DE TERMOS FINANCEIROS\s*\n', '', text).strip()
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


def chunks(path, source):
    result = []
    for location, text in sections(path):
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


def main():
    load_dotenv(ROOT / '.env')
    model = os.environ.get('EMBEDDING_MODEL', 'nomic-embed-text')
    embedder = OllamaEmbeddings(model=model, base_url=os.environ.get('OLLAMA_BASE_URL', 'http://localhost:11434'))
    uri = os.environ.get('DB_URI', 'postgresql://postgres:postgres@localhost:5433/langgraph')
    paths = sorted(p for p in CORPUS.rglob('*') if p.is_file() and p.suffix.lower() in {'.md', '.pdf'} and p.relative_to(CORPUS).as_posix() not in EXCLUDED)
    with psycopg.connect(uri) as conn:
        for path in paths:
            source = path.relative_to(CORPUS).as_posix()
            digest = hashlib.sha256(path.read_bytes() + f'\0{model}\0{PIPELINE_VERSION}'.encode()).hexdigest()
            with conn.transaction():
                # Serialize concurrent replacements of the same source.
                row = conn.execute('INSERT INTO rag.documents (source, fingerprint) VALUES (%s, %s) ON CONFLICT (source) DO UPDATE SET source = EXCLUDED.source RETURNING id, fingerprint', (source, digest)).fetchone()
                document_id, old_digest = row
                exists = conn.execute('SELECT 1 FROM rag.chunks WHERE document_id = %s LIMIT 1', (document_id,)).fetchone()
                if old_digest == digest and exists:
                    print(f'Unchanged: {source}')
                    continue
                pieces = chunks(path, source)
                inputs = [('search_document: ' + content) if model.split(':')[0] in {'nomic-embed-text', 'nomic-embed-text-v2-moe'} else content for _, content in pieces]
                vectors = embedder.embed_documents(inputs)
                if len(vectors) != len(pieces) or any(len(v) != 768 for v in vectors):
                    raise ValueError(f'{source}: embedding model must return one 768-dimensional vector per chunk')
                conn.execute('DELETE FROM rag.chunks WHERE document_id = %s', (document_id,))
                for position, ((location, content), vector) in enumerate(zip(pieces, vectors, strict=True)):
                    metadata = {'source': source, 'chunk_id': f'{source}#{position}', 'embedding_model': model, **location}
                    conn.execute('INSERT INTO rag.chunks (document_id, position, content, metadata, embedding) VALUES (%s, %s, %s, %s::jsonb, %s::public.vector)', (document_id, position, content, json.dumps(metadata, ensure_ascii=False), '[' + ','.join(map(str, vector)) + ']'))
                conn.execute('UPDATE rag.documents SET fingerprint = %s WHERE id = %s', (digest, document_id))
                print(f'Indexed {source}: {len(pieces)} chunks')


if __name__ == '__main__':
    main()


