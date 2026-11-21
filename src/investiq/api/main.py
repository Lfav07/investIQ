from fastapi import FastAPI
import uuid
from investiq.agent.agent import get_agent
from pydantic import BaseModel, Field

from investiq.api.schemas import ChatRequest, ChatResponse

app = FastAPI()






@app.get("/")
async def root():
    return {"message": "Hello World"}


@app.post("/chat", response_model=ChatResponse)
async def chat(request: ChatRequest):
    config = {"configurable": {"thread_id": request.chat_id}}
    with get_agent() as agent:
        agent_response = agent.invoke(
            {"messages": [{"role": "user", "content": request.message}]}, config=config
        )
        response = ChatResponse(
            message=agent_response["messages"][-1].content, chat_id=request.chat_id
        )
        return response
