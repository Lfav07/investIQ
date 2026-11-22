from typing import Annotated
from uuid import UUID, uuid4

from pydantic import BaseModel, Field, StringConstraints


class ChatRequest(BaseModel):
    message: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=10000)
    ] = Field(description="The user's message")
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
