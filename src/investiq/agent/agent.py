import asyncio
import logging
import os
from contextlib import asynccontextmanager

from dotenv import load_dotenv
from langchain.agents import create_agent
from langchain_ollama import ChatOllama
from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver

from investiq.tools.get_cdi_rate import get_cdi_rate
from investiq.tools.get_ipca import get_ipca
from investiq.tools.get_selic_rate import get_selic_rate
from investiq.tools.simulate_cdb import simulate_cdb

logger = logging.getLogger("uvicorn.error").getChild(__name__)

load_dotenv()

BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
MODEL = os.getenv("OLLAMA_MODEL", "qwen3.5:4b")
DB_URI = os.getenv("DB_URI", "postgresql://postgres:postgres@localhost:5433/langgraph")


def get_llm() -> ChatOllama:
    logger.info("Initializing Ollama client model=%s", MODEL)
    llm = ChatOllama(
        model=MODEL,
        base_url=BASE_URL,
        reasoning=False,
        temperature=0,
    )
    logger.info("Ollama client initialized model=%s", MODEL)
    return llm


def get_agent(checkpointer: AsyncPostgresSaver):
    logger.info("Initializing LangGraph agent checkpointer=%s", type(checkpointer).__name__)
    agent = create_agent(
        model=get_llm(),
        tools=[get_selic_rate, get_cdi_rate, get_ipca, simulate_cdb],
        checkpointer=checkpointer,
    )
    logger.info("LangGraph agent initialized")
    return agent
