from fastapi import FastAPI
import uuid
from investiq.agent.agent import get_agent
from pydantic import BaseModel, Field
app = FastAPI()

class ChatRequest(BaseModel):
    question: str
    chat_id: str = Field(default_factory=lambda: str(uuid.uuid4()))

@app.get("/")
async def root():
    return {"message": "Hello World"}


@app.post("/")
async def chat(request: ChatRequest):
    config = {"configurable": {"thread_id": request.chat_id}}
    with get_agent() as agent:
        response = agent.invoke(
            {"messages": [{"role": "user", "content": request.question}]}, config=config
        )
        return {
            "response": response["messages"][-1].content,
            "id": request.chat_id
        }
