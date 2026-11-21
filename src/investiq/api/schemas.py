from pydantic import BaseModel, Field
from uuid import UUID, uuid4


class ChatRequest(BaseModel):
    message: str = Field(
        min_length=1,
        max_length=10000,
        description="The user's message"
    )
    chat_id: UUID = Field(
        default_factory=uuid4,
        description="The conversation UUID"
    )


class ChatResponse(BaseModel):
    message: str = Field(
        description="The AI-generated response"
    )
    chat_id: UUID = Field(
        description="The conversation UUID"
    )