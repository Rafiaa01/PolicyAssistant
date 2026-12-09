import json
import logging
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from src.sessions.schemas import ConversationSession

logger = logging.getLogger(__name__)

BASE_DIR = Path(__file__).resolve().parents[2]
SESSIONS_FILE = BASE_DIR / "data" / "sessions.json"


def load_sessions() -> list[ConversationSession]:
    """Load conversation sessions from JSON."""

    if not SESSIONS_FILE.exists():
        return []

    with open(SESSIONS_FILE, "r", encoding="utf-8") as file:
        data = json.load(file)

    return [ConversationSession(**session) for session in data.get("sessions", [])]


def save_sessions(sessions: list[ConversationSession]) -> None:
    """Save sessions using a temporary file."""

    SESSIONS_FILE.parent.mkdir(parents=True, exist_ok=True)

    temp_file = SESSIONS_FILE.with_suffix(".tmp")

    data = {"sessions": [session.model_dump(mode="json") for session in sessions]}

    with open(temp_file, "w", encoding="utf-8") as file:
        json.dump(data, file, indent=4)

    temp_file.replace(SESSIONS_FILE)


def create_session(user_id: str) -> ConversationSession:
    """Create a new conversation session for an employee."""

    now = datetime.now(timezone.utc)

    session = ConversationSession(
        session_id=str(uuid4()),
        user_id=user_id,
        created_at=now,
        last_activity=now,
        is_active=True,
    )

    sessions = load_sessions()
    sessions.append(session)

    save_sessions(sessions)

    logger.info("Created conversation session for employee %s", user_id)

    return session

def get_or_create_session(user_id: str) -> ConversationSession:
    """Return the employee's existing session or create a new one."""

    sessions = load_sessions()

    # Find an existing session for this employee.
    for session in sessions:
        if session.user_id == user_id:
            # Reuse the session, even if it was previously deactivated.
            session.is_active = True
            session.last_activity = datetime.now(timezone.utc)

            save_sessions(sessions)

            logger.info(
                "Reusing existing conversation session for employee %s",
                user_id,
            )

            return session

    # Create a session only when the employee has none.
    return create_session(user_id)


def get_session(
    session_id: str,
    user_id: str,
) -> ConversationSession | None:
    """Retrieve an active session belonging to an employee."""

    sessions = load_sessions()

    for session in sessions:
        if (
            session.session_id == session_id
            and session.user_id == user_id
            and session.is_active
        ):
            return session

    return None


def list_sessions(user_id: str) -> list[ConversationSession]:
    """Retrieve all sessions belonging to an employee."""

    sessions = load_sessions()

    return [
        session
        for session in sessions
        if session.user_id == user_id and session.is_active
    ]


def update_session_activity(session_id: str) -> None:
    """Update the last activity timestamp of a session."""

    sessions = load_sessions()

    for session in sessions:
        if session.session_id == session_id and session.is_active:
            session.last_activity = datetime.now(timezone.utc)
            save_sessions(sessions)
            return


def deactivate_session(session_id: str, user_id: str) -> bool:
    """Deactivate a session belonging to an employee."""

    sessions = load_sessions()

    for session in sessions:
        if (
            session.session_id == session_id
            and session.user_id == user_id
            and session.is_active
        ):
            session.is_active = False
            session.last_activity = datetime.now(timezone.utc)

            save_sessions(sessions)
            logger.info("Deactivated conversation session %s", session_id)

            return True

    return False


def delete_session(session_id: str, user_id: str) -> bool:
    """Permanently delete a session belonging to an employee."""

    sessions = load_sessions()

    updated_sessions = [
        session
        for session in sessions
        if not (session.session_id == session_id and session.user_id == user_id)
    ]

    if len(updated_sessions) == len(sessions):
        return False

    save_sessions(updated_sessions)

    logger.info("Deleted conversation session %s", session_id)

    return True
