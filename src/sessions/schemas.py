from datetime import datetime, timezone
from typing import Literal

from pydantic import BaseModel, Field


class ConversationSession(BaseModel):
    session_id: str
    user_id: str
    created_at: datetime
    last_activity: datetime
    is_active: bool = True


class ConversationMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))  # noqa: UP017


class ConversationHistory(BaseModel):
    session_id: str
    user_id: str
    messages: list[ConversationMessage] = Field(default_factory=list)

class SessionWithHistory(ConversationSession):
    """Session details together with its complete conversation history."""

    messages: list[ConversationMessage] = Field(default_factory=list)