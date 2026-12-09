import logging

from src.employee.schemas import Employee
from src.policies.eligibility import evaluate_annual_leave_eligibility
from src.policies.faiss_services import search_policy_chunks
from src.policies.resolution import (
    get_applicable_base_policy,
    get_applicable_office_addenda,
    get_resolved_policy_sections,
)
from src.rag.answer_generation import generate_policy_answer
from src.rag.question_retrival import extract_policy_question

logger = logging.getLogger(__name__)

RETRIEVAL_TOP_K = 5


def retrieve_and_answer(
    question: str,
    employee: Employee,
    conversation_history: list[dict] | None = None,
) -> dict:
    """
    Coordinate question extraction, policy resolution,
    eligibility evaluation, FAISS retrieval, and answer generation.
    """

    if not question or not question.strip():
        raise ValueError("Question cannot be empty.")

    conversation_history = conversation_history or []

    try:
        # 1. Extract policy family and relevant date using conversation history.
        extracted_question = extract_policy_question(
            question=question,
            conversation_history=conversation_history,
        )

        policy_family = extracted_question["policy_family"]
        policy_date = extracted_question["policy_date"]
        if not extracted_question.get("supported", True):
            logger.info(
                "Question is outside supported policy families for employee %s",
                employee.user_id,
            )

            return {
                "answer": (
                    "The available HR policy documents do not contain "
                    "information about this topic. Please contact HR "
                    "for further clarification."
                ),
                "policy_family": None,
                "policy_date": None,
                "sources": [],
            }
        logger.info(
            "Processing policy question: family=%s, date=%s, employee=%s",
            policy_family,
            policy_date,
            employee.user_id,
        )

        # 2. Resolve the applicable base policy.
        base_policy = get_applicable_base_policy(
            policy_family=policy_family,
            office=employee.office,
            employment_type=employee.employment_type,
            policy_date=policy_date,
        )

        # 3. Find applicable office addenda.
        addenda = get_applicable_office_addenda(
            base_policy=base_policy,
            office=employee.office,
            employment_type=employee.employment_type,
            policy_date=policy_date,
        )

        # 4. Evaluate annual leave eligibility deterministically.
        eligibility_result = None

        if policy_family == "annual_leave":
            karachi_addendum_applies = any(
                addendum.document_id == "HR-AL-KHI" for addendum in addenda
            )

            eligibility_result = evaluate_annual_leave_eligibility(
                joining_date=employee.joining_date,
                office=employee.office,
                employment_type=employee.employment_type,
                policy_version=base_policy.version,
                policy_date=policy_date,
                karachi_addendum_applies=karachi_addendum_applies,
            )

            logger.info(
                "Annual leave eligibility evaluated for employee %s: %s",
                employee.user_id,
                eligibility_result,
            )

        # 5. Determine the exact sections available for retrieval.
        resolved_sections = get_resolved_policy_sections(
            base_policy=base_policy,
            addenda=addenda,
        )

        # 6. Build the allowed document-version scope.
        allowed_document_versions = [(base_policy.document_id, base_policy.version)]

        allowed_document_versions.extend(
            (addendum.document_id, addendum.version) for addendum in addenda
        )

        # 7. Identify mandatory replacement sections from addenda.
        mandatory_sections = {}

        for addendum in addenda:
            if addendum.amends:
                mandatory_sections[addendum.document_id] = (
                    addendum.amends.sections_replaced
                )

        # 8. Retrieve chunks within the resolved policy scope.
        retrieved_chunks = search_policy_chunks(
            query=question,
            top_k=RETRIEVAL_TOP_K,
            allowed_document_versions=allowed_document_versions,
            allowed_sections=resolved_sections,
            mandatory_sections=mandatory_sections,
        )

        logger.info(
            "Retrieved %s policy chunks for employee %s",
            len(retrieved_chunks),
            employee.user_id,
        )

        # 9. Generate the employee-specific answer using conversation history.
        answer = generate_policy_answer(
            question=question,
            retrieved_chunks=retrieved_chunks,
            employee=employee,
            eligibility_result=eligibility_result,
            conversation_history=conversation_history,
        )

        # 10. Collect unique source references.
        sources = []
        seen_sources = set()

        for chunk in retrieved_chunks:
            source = (
                chunk["document_id"],
                chunk["version"],
                chunk["section"],
            )

            if source not in seen_sources:
                seen_sources.add(source)

                sources.append(
                    {
                        "document_id": chunk["document_id"],
                        "version": chunk["version"],
                        "section": chunk["section"],
                    }
                )

        logger.info(
            "Policy question processing completed for employee %s",
            employee.user_id,
        )

        return {
            "answer": answer,
            "policy_family": policy_family,
            "policy_date": policy_date,
            "sources": sources,
        }

    except Exception:
        logger.exception(
            "Policy retrieval failed for employee %s",
            employee.user_id,
        )
        raise
