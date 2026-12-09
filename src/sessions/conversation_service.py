import json
import logging
from pathlib import Path

from src.sessions.schemas import (
    ConversationHistory,
    ConversationMessage,
)

logger = logging.getLogger(__name__)

BASE_DIR = Path(__file__).resolve().parents[2]
CONVERSATIONS_FILE = BASE_DIR / "data" / "conversations.json"


def load_conversations() -> list[ConversationHistory]:
    """Load all conversation histories from JSON."""

    if not CONVERSATIONS_FILE.exists():
        return []

    with open(CONVERSATIONS_FILE, "r", encoding="utf-8") as file:
        data = json.load(file)

    return [
        ConversationHistory(**conversation)
        for conversation in data.get("conversations", [])
    ]


def save_conversations(
    conversations: list[ConversationHistory],
) -> None:
    """Save conversation histories using a temporary file."""

    CONVERSATIONS_FILE.parent.mkdir(parents=True, exist_ok=True)

    temp_file = CONVERSATIONS_FILE.with_suffix(".tmp")

    data = {
        "conversations": [
            conversation.model_dump(mode="json") for conversation in conversations
        ]
    }

    with open(temp_file, "w", encoding="utf-8") as file:
        json.dump(data, file, indent=4)

    temp_file.replace(CONVERSATIONS_FILE)


def get_or_create_conversation(
    session_id: str,
    user_id: str,
) -> ConversationHistory:
    """Return the existing conversation or create one for the session."""

    conversations = load_conversations()

    for conversation in conversations:
        if conversation.session_id == session_id and conversation.user_id == user_id:
            return conversation

    conversation = ConversationHistory(
        session_id=session_id,
        user_id=user_id,
    )

    conversations.append(conversation)
    save_conversations(conversations)

    logger.info(
        "Created conversation history for employee %s",
        user_id,
    )

    return conversation


def add_message(
    session_id: str,
    user_id: str,
    role: str,
    content: str,
) -> ConversationHistory:
    """Add a user or assistant message to the conversation."""

    get_or_create_conversation(session_id, user_id)

    conversations = load_conversations()

    for stored_conversation in conversations:
        if (
            stored_conversation.session_id == session_id
            and stored_conversation.user_id == user_id
        ):
            message = ConversationMessage(
                role=role,
                content=content,
            )

            stored_conversation.messages.append(message)
            save_conversations(conversations)

            logger.info(
                "Saved %s message for employee %s",
                role,
                user_id,
            )

            return stored_conversation

    raise ValueError(f"Conversation not found for employee {user_id}.")


def get_conversation_history(
    session_id: str,
    user_id: str,
) -> ConversationHistory:
    """Retrieve conversation history or create an empty history."""

    return get_or_create_conversation(session_id, user_id)


def delete_conversation(
    session_id: str,
    user_id: str,
) -> bool:
    """Permanently delete conversation history for a session."""

    conversations = load_conversations()

    updated_conversations = [
        conversation
        for conversation in conversations
        if not (
            conversation.session_id == session_id and conversation.user_id == user_id
        )
    ]

    if len(updated_conversations) == len(conversations):
        return False

    save_conversations(updated_conversations)

    logger.info(
        "Deleted conversation history for employee %s",
        user_id,
    )

    return True
