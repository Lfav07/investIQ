import logging
import json
import re
from contextlib import asynccontextmanager
from time import perf_counter

from fastapi import FastAPI, Request
from fastapi.responses import StreamingResponse
from langchain.messages import AIMessage
from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver

from investiq.agent.agent import DB_URI, get_agent
from investiq.api.schemas import ChatRequest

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


def _visible_text(message: AIMessage) -> str:
    if message.tool_calls or message.invalid_tool_calls:
        return ""
    content = message.content
    if isinstance(content, list):
        content = "".join(
            block.get("text", "") for block in content
            if isinstance(block, dict) and block.get("type") == "text"
        )
    if not isinstance(content, str):
        return ""
    # Some models place their private chain of thought in text tags.
    return re.sub(r"<think>.*?(?:</think>|$)", "", content, flags=re.DOTALL | re.IGNORECASE)


def _event(**data: str) -> str:
    return json.dumps(data, ensure_ascii=False) + "\n"


@app.post("/chat", response_class=StreamingResponse, responses={200: {"content": {"application/x-ndjson": {}}}})
async def chat(body: ChatRequest, request: Request):
    started = perf_counter()
    logger.info("Chat request started chat_id=%s", body.chat_id)
    chat_id = str(body.chat_id)
    config = {"configurable": {"thread_id": body.chat_id}}

    async def events():
        yield _event(type="start", chat_id=chat_id)
        try:
            async for update in request.app.state.agent.astream(
                {"messages": [{"role": "user", "content": body.message}]},
                config=config, stream_mode="updates",
            ):
                for state in update.values():
                    if not isinstance(state, dict):
                        continue
                    for message in state.get("messages", []):
                        if isinstance(message, AIMessage):
                            text = _visible_text(message)
                            if text:
                                yield _event(type="delta", message=text)
        except Exception:
            logger.exception("Chat request failed chat_id=%s", chat_id)
            yield _event(type="error", message="Não foi possível concluir a resposta. Tente novamente.")
            return
        logger.info("Chat request completed chat_id=%s duration_ms=%.1f", chat_id, (perf_counter() - started) * 1000)
        yield _event(type="done", chat_id=chat_id)

    return StreamingResponse(events(), media_type="application/x-ndjson")
