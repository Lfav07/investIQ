"""Recuperação de trechos do corpus por similaridade vetorial."""

import argparse
import asyncio
import json
import os

import psycopg
from langchain_ollama import OllamaEmbeddings
from psycopg.rows import dict_row

from investiq.config import load_config
MAX_CHUNKS = 6
EMBEDDING_DIMENSIONS = 768
# Temporary quarantine: chunk #0 of this CVM-derived file says R$ 1 today
# is worth less than R$ 1 in the future, then gives the opposite inflation
# relationship. Keep it out of retrieval until the source summary is reviewed.
SEARCH_EXCLUDED_SOURCES = (
    "tesouro/titulos-bancarios.md",
    "fundamentos/cvm-por-que-investir-inflacao.md",
)

SEARCH_SQL = """
    SELECT content, metadata,
           embedding OPERATOR(public.<=>) %s::public.vector AS cosine_distance
    FROM rag.chunks
    WHERE metadata->>'embedding_model' = %s
      AND metadata->>'source' <> ALL(%s)
    ORDER BY cosine_distance, document_id, position
    LIMIT %s
"""


class PgVectorRetriever:
    """Consulta somente os trechos indexados com o modelo de embedding ativo."""

    def __init__(self) -> None:
        load_config()
        self.db_uri = os.getenv("DB_URI", "postgresql://postgres:postgres@localhost:5433/langgraph")
        self.embedding_model = os.getenv("EMBEDDING_MODEL", "nomic-embed-text")
        self.embedder = OllamaEmbeddings(
            model=self.embedding_model,
            base_url=os.getenv("OLLAMA_BASE_URL", "http://localhost:11434"),
            client_kwargs={"timeout": 15.0},
        )

    async def search(self, query: str) -> list[dict]:
        query = query.strip()
        if not query:
            raise ValueError("Informe uma consulta com texto.")
        if self.embedding_model.split(":")[0] in {"nomic-embed-text", "nomic-embed-text-v2-moe"}:
            query = f"search_query: {query}"

        embedding = await self.embedder.aembed_query(query)
        if len(embedding) != EMBEDDING_DIMENSIONS:
            raise ValueError(f"O embedding da consulta deve ter {EMBEDDING_DIMENSIONS} dimensões.")
        vector = "[" + ",".join(map(str, embedding)) + "]"

        async with await psycopg.AsyncConnection.connect(
            self.db_uri, connect_timeout=5, options="-c statement_timeout=5000", row_factory=dict_row
        ) as connection:
            cursor = await connection.execute(
                SEARCH_SQL, (vector, self.embedding_model, list(SEARCH_EXCLUDED_SOURCES), MAX_CHUNKS)
            )
            return await cursor.fetchall()


async def _main(queries: list[str]) -> None:
    retriever = PgVectorRetriever()
    for query in queries:
        chunks = await retriever.search(query)
        print(json.dumps({"query": query, "chunks": chunks}, ensure_ascii=False))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Consulta a base vetorial do InvestIQ.")
    parser.add_argument("queries", nargs="+", metavar="consulta")
    args = parser.parse_args()
    try:
        with asyncio.Runner(loop_factory=asyncio.SelectorEventLoop) as runner:
            runner.run(_main(args.queries))
    except ValueError as error:
        parser.error(str(error))
