from contextlib import contextmanager
import os

from dotenv import load_dotenv
from langchain.agents import create_agent
from langchain_ollama import ChatOllama
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.checkpoint.postgres import PostgresSaver

from investiq.api.schemas import ChatResponse

load_dotenv()

BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
MODEL = os.getenv("OLLAMA_MODEL", "qwen3.5:4b")
DB_URI = os.getenv("DB_URI", "postgresql://postgres:postgres@localhost:5433/langgraph")


def get_llm() -> ChatOllama:
    llm = ChatOllama(
        model=MODEL,
        base_url=BASE_URL,
        reasoning=False,
        temperature=0,
    )
    return llm


@contextmanager
def get_agent():
    with PostgresSaver.from_conn_string(DB_URI) as checkpointer:
        checkpointer.setup()
        yield create_agent(model=get_llm(), checkpointer=checkpointer)


def main():
    with get_agent() as agent:
        result = agent.invoke(
            {"messages": [{"role": "user", "content": "Hello!"}]},
            config={"configurable": {"thread_id": "manual-test"}},
        )
        print(result["messages"][-1].content)

if __name__ == "__main__":
    main()



