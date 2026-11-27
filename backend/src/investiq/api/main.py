import logging
from contextlib import asynccontextmanager
from time import perf_counter

from fastapi import FastAPI, Request
from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver

from backend.src.investiq.agent.agent import DB_URI, get_agent
from backend.src.investiq.api.schemas import ChatRequest, ChatResponse

logger = logging.getLogger("uvicorn.error").getChild(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Opening Postgres checkpointer")
    async with AsyncPostgresSaver.from_conn_string(DB_URI) as checkpointer:
        await checkpointer.setup()
        logger.info("Postgres checkpointer initialized")
        app.state.agent = get_agent(checkpointer=checkpointer)
        yield
    logger.info("Postgres checkpointer closed")


app = FastAPI(lifespan=lifespan)


@app.get("/")
async def root():
    return {"message": "Hello World"}


@app.post("/chat", response_model=ChatResponse)
async def chat(body: ChatRequest, request: Request):
    started = perf_counter()
    logger.info("Chat request started chat_id=%s", body.chat_id)
    config = {"configurable": {"thread_id": body.chat_id}}
    try:
        agent = request.app.state.agent
        agent_response = await agent.ainvoke(
            {"messages": [{"role": "user", "content": body.message}]}, config=config
        )
        response = ChatResponse(
            message=agent_response["messages"][-1].content, chat_id=body.chat_id
        )
    except Exception as error:
        logger.error(
            "Chat request failed chat_id=%s duration_ms=%.1f error_type=%s",
            body.chat_id,
            (perf_counter() - started) * 1000,
            type(error).__name__,
        )
        raise
    logger.info(
        "Chat request completed chat_id=%s duration_ms=%.1f",
        body.chat_id,
        (perf_counter() - started) * 1000,
    )
    return response
