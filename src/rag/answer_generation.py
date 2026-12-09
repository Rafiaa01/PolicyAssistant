import logging

from openai import OpenAI

from src.employee.schemas import Employee
from src.prompt.user_prompt import user_prompt
from src.rag.answer_validation import validate_answer_citations

logger = logging.getLogger(__name__)

client = OpenAI()

NOT_COVERED_ANSWER = (
    "This information is not covered in the applicable policy documents."
)


def build_policy_context(retrieved_chunks: list[dict]) -> str:
    """Build policy context with document and section references."""

    context_parts = []

    for chunk in retrieved_chunks:
        context_parts.append(
            f"[Document: {chunk['document_id']}, "
            f"Version: {chunk['version']}, "
            f"Section: {chunk['section']}]\n"
            f"{chunk['content']}"
        )

    return "\n\n".join(context_parts)


def build_employee_context(employee: Employee) -> str:
    """Build employee-specific context."""

    return (
        f"Employee ID: {employee.user_id}\n"
        f"Name: {employee.name}\n"
        f"Office: {employee.office}\n"
        f"Department: {employee.department}\n"
        f"Employment type: {employee.employment_type}\n"
        f"Joining date: {employee.joining_date}\n"
        f"Employment status: {employee.status}"
    )


def build_eligibility_context(
    eligibility_result: dict | None,
) -> str:
    """Format deterministic eligibility results for answer generation."""

    if eligibility_result is None:
        return "No separate eligibility calculation was performed."

    return (
        f"Eligibility: {eligibility_result['eligible']}\n"
        f"Entitlement days: {eligibility_result['entitlement_days']}\n"
        f"Condition: {eligibility_result['condition']}\n"
        f"Reason: {eligibility_result['reason']}"
    )


def build_conversation_context(
    conversation_history: list[dict] | None,
) -> str:
    """Format recent conversation messages for follow-up understanding."""

    if not conversation_history:
        return "No previous conversation history is available."

    recent_messages = conversation_history[-10:]

    context_parts = []

    for message in recent_messages:
        role = message.get("role", "unknown")
        content = message.get("content", "")

        if content:
            context_parts.append(f"{role.capitalize()}: {content}")

    if not context_parts:
        return "No previous conversation history is available."

    return "\n".join(context_parts)


def generate_policy_answer(
    question: str,
    retrieved_chunks: list[dict],
    employee: Employee,
    eligibility_result: dict | None = None,
    conversation_history: list[dict] | None = None,
) -> str:
    """Generate an employee-specific answer grounded in retrieved policies."""

    if not retrieved_chunks:
        return NOT_COVERED_ANSWER

    policy_context = build_policy_context(retrieved_chunks)
    employee_context = build_employee_context(employee)
    eligibility_context = build_eligibility_context(eligibility_result)
    conversation_context = build_conversation_context(conversation_history)

    prompt = (
        user_prompt.replace("{{EMPLOYEE_CONTEXT}}", employee_context)
        .replace("{{QUESTION}}", question)
        .replace("{{CONTEXT}}", policy_context)
        .replace("{{ELIGIBILITY_CONTEXT}}", eligibility_context)
        + "\n\nPrevious conversation history:\n"
        + conversation_context
        + "\n\nUse previous conversation history only to understand "
        "the employee's current question and its references. "
        "Do not treat previous assistant answers or user messages "
        "as authoritative policy evidence. Base policy claims only "
        "on the supplied applicable policy context and eligibility results."
    )

    try:
        response = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[
                {
                    "role": "system",
                    "content": (
                    "You are an HR policy assistant. "
                    "Answer only using the supplied applicable policy "
                    "context, employee information, and deterministic "
                    "eligibility evaluation. "
                    "\n\n"
                    "CRITICAL ELIGIBILITY RULES:\n"
                    "1. When a deterministic eligibility evaluation is provided, "
                    "treat it as authoritative for the calculated entitlement, "
                    "eligibility status, and conditions.\n"
                    "2. Never calculate, recalculate, increase, decrease, or "
                    "override the entitlement days independently.\n"
                    "3. Your answer must report the exact entitlement_days "
                    "provided in the eligibility evaluation.\n"
                    "4. Use the supplied reason to explain how eligibility "
                    "was determined.\n"
                    "5. Policy text provides supporting evidence, but must not "
                    "override the deterministic eligibility result.\n"
                    "6. If no deterministic eligibility evaluation was performed, "
                    "answer using the applicable policy context and employee details.\n"
                    "\n"
                    "Use conversation history only to understand follow-up questions. "
                    "Do not invent policy rules or rely on previous answers as policy evidence."
                
                    ),
                },
                {
                    "role": "user",
                    "content": prompt,
                },
            ],
            temperature=0,
        )

        answer = response.choices[0].message.content or ""

        if not answer.strip():
            return NOT_COVERED_ANSWER

        validation_result = validate_answer_citations(
            answer=answer,
            retrieved_chunks=retrieved_chunks,
        )

        if not validation_result["is_valid"]:
            logger.warning(
                "Generated answer failed citation validation: %s",
                validation_result["errors"],
            )
            return NOT_COVERED_ANSWER

        return answer

    except Exception:
        logger.exception("Policy answer generation failed.")
        raise
