
import json
import logging
from datetime import date

from openai import OpenAI

from src.prompt.extraction_system_prompt import extraction_system_prompt
from src.prompt.extraction_user_prompt import extraction_user_prompt

logger = logging.getLogger(__name__)

CHAT_MODEL = "gpt-4o-mini"

ALLOWED_FAMILIES = {
    "annual_leave",
    "sick_leave",
    "attendance",
    "remote_work",
    "parental_leave",
    "employee_benefits",
}


def extract_policy_question(
    question: str,
    conversation_history: list[dict] | None = None,
) -> dict:
    """
    Extract policy family and relevant date from an employee question.

    Returns supported=False when the question is outside the
    available policy families.
    """

    if not question or not question.strip():
        raise ValueError("Question cannot be empty.")

    current_date = date.today()
    conversation_history = conversation_history or []

    history_context = ""

    if conversation_history:
        history_context = "\nPrevious conversation:\n"

        for message in conversation_history[-10:]:
            role = message.get("role")
            content = message.get("content")

            if role in {"user", "assistant"} and content:
                history_context += f"{role}: {content}\n"

    formatted_prompt = extraction_user_prompt.replace(
        "{{CURRENT_DATE}}", current_date.isoformat()
    ).replace("{{QUESTION}}", question.strip())

    formatted_prompt += (
        f"\n{history_context}"
        "\nUse previous conversation only to understand the context "
        "of the current question. Identify the policy family requested "
        "by the current question. If the current question is a follow-up, "
        "use previous messages to understand its subject. "
        "Do not treat previous assistant answers as policy evidence. "
        "If the question does not concern any of the supported policy "
        "families, return policy_family as null. "
        "Supported families are: annual_leave, sick_leave, attendance, "
        "remote_work, parental_leave, employee_benefits. "
        "If the current question explicitly mentions a date, use that date. "
        "Otherwise, retain a previously established policy date when "
        "the follow-up clearly refers to the same policy discussion. "
        "If no date is established, use the current date."
    )

    try:
        client = OpenAI()

        response = client.chat.completions.create(
            model=CHAT_MODEL,
            temperature=0,
            response_format={"type": "json_object"},
            messages=[
                {
                    "role": "system",
                    "content": extraction_system_prompt,
                },
                {
                    "role": "user",
                    "content": formatted_prompt,
                },
            ],
        )

        content = response.choices[0].message.content

        if not content:
            raise ValueError("The LLM returned an empty extraction result.")

        extracted_data = json.loads(content)

        policy_family = extracted_data.get("policy_family")

        if policy_family not in ALLOWED_FAMILIES:
            logger.info(
                "Question is outside supported policy families: %s",
                policy_family,
            )

            return {
                "supported": False,
                "policy_family": None,
                "policy_date": None,
            }

        policy_date = extracted_data.get("policy_date")

        if not policy_date:
            raise ValueError("The LLM did not return a policy date.")

        parsed_date = date.fromisoformat(policy_date)

        logger.info(
            "Policy question extracted: family=%s, date=%s",
            policy_family,
            parsed_date,
        )

        return {
            "supported": True,
            "policy_family": policy_family,
            "policy_date": parsed_date,
        }

    except (json.JSONDecodeError, TypeError, ValueError):
        logger.exception("Invalid policy question extraction result.")
        raise

    except Exception:
        logger.exception("Failed to extract policy question.")
        raise
