import logging

from fastapi import APIRouter, Depends, HTTPException

from src.auth.api_key import verify_api_key
from src.employee.employe_service import get_employee
from src.rag.retrieval import retrieve_and_answer
from src.rag.schemas import AskRequest, AskResponse
from src.sessions.conversation_service import (
    add_message,
    get_conversation_history,
)
from src.sessions.session_service import (
    get_or_create_session,
    update_session_activity,
)

logger = logging.getLogger(__name__)

router = APIRouter(
    tags=["Policy Questions"],
    dependencies=[Depends(verify_api_key)],
)


@router.post("/ask", response_model=AskResponse)
async def ask_policy_question(request: AskRequest):
    try:
        # 1. Retrieve employee information.
        employee = get_employee(request.user_id)

        if employee is None:
            raise HTTPException(
                status_code=404,
                detail="Employee not found",
            )

        # 2. Check employee status.
        if employee.status.lower() != "active":
            raise HTTPException(
                status_code=403,
                detail="Inactive employees cannot access policy assistance",
            )

        logger.info(
            "Policy question received from employee: %s",
            employee.user_id,
        )

        # 3. Get or create the employee's persistent session.
        session = get_or_create_session(employee.user_id)

        # 4. Load previous conversation history before saving
        # the current question.
        conversation = get_conversation_history(
            session_id=session.session_id,
            user_id=employee.user_id,
        )

        conversation_history = [
            {
                "role": message.role,
                "content": message.content,
            }
            for message in conversation.messages
        ]

        # 5. Save the current employee question.
        add_message(
            session_id=session.session_id,
            user_id=employee.user_id,
            role="user",
            content=request.question,
        )

        # 6. Execute the policy retrieval workflow with previous history.
        result = retrieve_and_answer(
            question=request.question,
            employee=employee,
            conversation_history=conversation_history,
        )

        # 7. Save the assistant's answer.
        add_message(
            session_id=session.session_id,
            user_id=employee.user_id,
            role="assistant",
            content=result["answer"],
        )

        # 8. Update session activity.
        update_session_activity(session.session_id)

        logger.info(
            "Conversation updated for employee %s, session %s",
            employee.user_id,
            session.session_id,
        )

        # 9. Return the structured response.
        return AskResponse(**result)

    except HTTPException:
        raise

    except ValueError as exc:
        logger.warning(
            "Policy question could not be processed: %s",
            str(exc),
        )

        raise HTTPException(
            status_code=422,
            detail=str(exc),
        )

    except Exception:
        logger.exception("Unexpected error while processing policy question.")

        raise HTTPException(
            status_code=500,
            detail="Unable to process policy question",
        )
