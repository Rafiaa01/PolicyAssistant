import logging

from fastapi import APIRouter, Depends, HTTPException

from src.auth.api_key import verify_api_key
from src.employee.employe_service import get_employee
from src.sessions.conversation_service import (
    delete_conversation,
    get_conversation_history,
)
from src.sessions.schemas import ConversationSession, SessionWithHistory
from src.sessions.session_service import (
    delete_session,
    get_or_create_session,
    get_session,
    list_sessions,
)

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/sessions",
    tags=["Session Management"],
    dependencies=[Depends(verify_api_key)],
)


@router.post("/{user_id}", response_model=ConversationSession)
async def create_employee_session(user_id: str):
    """Return an existing session or create a new one."""

    employee = get_employee(user_id)

    if employee is None:
        raise HTTPException(status_code=404, detail="Employee not found")

    if employee.status != "active":
        raise HTTPException(status_code=403, detail="Employee is inactive")

    session = get_or_create_session(user_id)

    logger.info("Session retrieved or created for employee %s", user_id)

    return session


@router.get("/{user_id}", response_model=list[ConversationSession])
async def get_employee_sessions(user_id: str):
    """Retrieve all active sessions belonging to an employee."""

    employee = get_employee(user_id)

    if employee is None:
        raise HTTPException(status_code=404, detail="Employee not found")

    return list_sessions(user_id)


@router.get(
    "/{user_id}/{session_id}",
    response_model=ConversationSession,
)
async def get_employee_session(user_id: str, session_id: str):
    """Retrieve a specific session belonging to an employee."""

    employee = get_employee(user_id)

    if employee is None:
        raise HTTPException(status_code=404, detail="Employee not found")

    session = get_session(session_id, user_id)

    if session is None:
        raise HTTPException(status_code=404, detail="Session not found")

    return session


@router.delete("/{user_id}/{session_id}")
async def delete_employee_session(user_id: str, session_id: str):
    """Permanently delete an employee's session and conversation history."""

    employee = get_employee(user_id)

    if employee is None:
        raise HTTPException(status_code=404, detail="Employee not found")

    deleted = delete_session(session_id, user_id)

    if not deleted:
        raise HTTPException(status_code=404, detail="Session not found")

    delete_conversation(session_id, user_id)

    logger.info(
        "Session and conversation history deleted for employee %s",
        user_id,
    )

    return {
        "message": "Session and conversation history deleted successfully",
        "session_id": session_id,
    }


@router.get(
    "/{user_id}/{session_id}/history",
    response_model=SessionWithHistory,
)
async def get_employee_session_history(
    user_id: str,
    session_id: str,
):
    """Retrieve session details with complete conversation history."""

    employee = get_employee(user_id)

    if employee is None:
        raise HTTPException(status_code=404, detail="Employee not found")

    session = get_session(session_id, user_id)

    if session is None:
        raise HTTPException(status_code=404, detail="Session not found")

    conversation = get_conversation_history(session_id, user_id)

    return SessionWithHistory(
        **session.model_dump(),
        messages=conversation.messages,
    )
