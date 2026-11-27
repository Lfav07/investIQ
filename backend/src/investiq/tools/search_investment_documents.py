import logging
from typing import Annotated

import httpx
import psycopg
from langchain.tools import tool
from ollama import ResponseError
from pydantic import Field, StringConstraints

from backend.src.investiq.rag.retrieval import PgVectorRetriever

logger = logging.getLogger(__name__)
retriever = PgVectorRetriever()


@tool
async def search_investment_documents(
    query: Annotated[
        str,
        StringConstraints(strip_whitespace=True, min_length=1),
        Field(description="Pergunta ou termos para pesquisar na base de investimentos"),
    ],
) -> dict:
    """Busca até seis trechos da base educativa para responder e citar conceitos de investimento.

    Inclua na resposta a referência em citation de cada trecho usado como evidência.
    """
    try:
        chunks = await retriever.search(query)
    except (httpx.HTTPError, psycopg.Error, ConnectionError, ResponseError, ValueError) as error:
        logger.warning("Falha ao consultar a base de investimentos (%s)", type(error).__name__)
        return {"error": "Não foi possível consultar a base de investimentos."}

    results = []
    for chunk in chunks:
        metadata = chunk["metadata"]
        if "page" in metadata:
            location = f", p. {metadata['page']}"
        elif metadata.get("section"):
            location = f", seção «{metadata['section']}»"
        else:
            location = ""
        results.append({
            "citation": f"{metadata['source']}{location}",
            "content": chunk["content"],
            "metadata": metadata,
        })
    return {"chunks": results}
