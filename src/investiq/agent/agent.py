import asyncio
import logging
import os
from contextlib import asynccontextmanager

from dotenv import load_dotenv
from langchain.agents import create_agent
from langchain_ollama import ChatOllama
from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver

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
    agent = create_agent(model=get_llm(), checkpointer=checkpointer)
    logger.info("LangGraph agent initialized")
    return agent


@asynccontextmanager
async def open_agent():
    async with AsyncPostgresSaver.from_conn_string(DB_URI) as checkpointer:
        await checkpointer.setup()
        yield get_agent(checkpointer=checkpointer)


async def main():
    async with open_agent() as agent:
        result = await agent.ainvoke(
            {"messages": [{"role": "user", "content": "Hello!"}]},
            config={"configurable": {"thread_id": "manual-test"}},
        )
        print(result["messages"][-1].content)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    asyncio.run(main(), loop_factory=asyncio.SelectorEventLoop)
