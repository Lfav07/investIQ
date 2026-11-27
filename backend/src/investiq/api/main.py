import logging
import json
from contextlib import asynccontextmanager
from time import perf_counter

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import StreamingResponse
from langchain.messages import AIMessage, ToolMessage
from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver

from investiq.agent.agent import DB_URI, get_agent
from investiq.api.schemas import ChatRequest, ChatResponse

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


class _VisibleTextFilter:
    """Remove reasoning tags even when they span model chunks."""

    def __init__(self):
        self.pending = ""
        self.thinking = False

    def feed(self, text: str) -> str:
        self.pending += text
        visible = []
        while self.pending:
            tag = "</think>" if self.thinking else "<think>"
            position = self.pending.lower().find(tag)
            if position >= 0:
                if not self.thinking:
                    visible.append(self.pending[:position])
                self.pending = self.pending[position + len(tag):]
                self.thinking = not self.thinking
                continue
            # Retain only a suffix that could be the beginning of a tag.
            keep = 0
            for length in range(1, min(len(self.pending), len(tag) - 1) + 1):
                if tag.startswith(self.pending[-length:].lower()):
                    keep = length
            if not self.thinking:
                visible.append(self.pending[:-keep] if keep else self.pending)
            self.pending = self.pending[-keep:] if keep else ""
            break
        return "".join(visible)

    def finish(self) -> str:
        text = "" if self.thinking else self.pending
        self.pending = ""
        return text


def _message_text(message: AIMessage) -> str:
    content = message.content
    if isinstance(content, list):
        return "".join(
            block.get("text", "") for block in content
            if isinstance(block, dict) and block.get("type") == "text"
            and isinstance(block.get("text"), str)
        )
    return content if isinstance(content, str) else ""


def _event(**data: str) -> str:
    return json.dumps(data, ensure_ascii=False) + "\n"


def _chat_events(body: ChatRequest, request: Request):
    started = perf_counter()
    logger.info("Chat request started chat_id=%s", body.chat_id)
    chat_id = str(body.chat_id)
    config = {"configurable": {"thread_id": body.chat_id}}

    async def events():
        yield _event(type="start", chat_id=chat_id)
        try:
            # Buffer model messages until the run completes: text before a tool call
            # is intermediate and must not be shown as a final financial answer.
            text_filter = _VisibleTextFilter()
            current_id = None
            candidate = []
            tool_calls = 0
            async for message, metadata in request.app.state.agent.astream(
                {"messages": [{"role": "user", "content": body.message}]},
                config=config, stream_mode="messages",
            ):
                if isinstance(message, ToolMessage):
                    logger.info("Tool result chat_id=%s tool=%s status=%s", chat_id, message.name, message.status)
                    continue
                if not isinstance(message, AIMessage):
                    continue
                reason = message.response_metadata.get("done_reason")
                if reason:
                    logger.info("Model generation ended chat_id=%s reason=%s output_tokens=%s",
                                chat_id, reason, message.response_metadata.get("eval_count"))
                    if reason == "length":
                        logger.warning("Model output truncated chat_id=%s", chat_id)
                        yield _event(type="error", message="A resposta excedeu o limite de geração e ficou incompleta. Tente novamente ou divida a pergunta.")
                        return
                if message.id != current_id:
                    text_filter = _VisibleTextFilter()
                    candidate = []
                    current_id = message.id
                if message.tool_calls or message.invalid_tool_calls or getattr(message, "tool_call_chunks", None):
                    candidate = []
                    tool_calls += len(message.tool_calls or message.invalid_tool_calls or [])
                    continue
                text = text_filter.feed(_message_text(message))
                if text:
                    candidate.append(text)
            candidate.append(text_filter.finish())
            answer = "".join(candidate)
            if not answer.strip():
                logger.warning("Agent returned no visible response chat_id=%s", chat_id)
                yield _event(type="error", message="Não foi possível gerar uma resposta completa. Tente novamente.")
                return
            yield _event(type="delta", message=answer)
            logger.info("Agent completed chat_id=%s tool_calls=%s", chat_id, tool_calls)
        except Exception:
            logger.exception("Chat request failed chat_id=%s", chat_id)
            yield _event(type="error", message="Não foi possível concluir a resposta. Tente novamente.")
            return
        logger.info("Chat request completed chat_id=%s duration_ms=%.1f", chat_id, (perf_counter() - started) * 1000)
        yield _event(type="done", chat_id=chat_id)

    return events()


@app.post("/chat", response_class=StreamingResponse, responses={200: {"content": {"application/x-ndjson": {}}}})
async def chat(body: ChatRequest, request: Request):
    return StreamingResponse(_chat_events(body, request), media_type="application/x-ndjson")


@app.post("/direct-chat", response_model=ChatResponse)
async def direct_chat(body: ChatRequest, request: Request):
    """Return the completed answer as a single JSON object."""
    answer = []
    async for line in _chat_events(body, request):
        event = json.loads(line)
        if event["type"] == "delta":
            answer.append(event["message"])
        elif event["type"] == "error":
            raise HTTPException(status_code=502, detail=event["message"])
    return ChatResponse(message="".join(answer), chat_id=body.chat_id)
