import json
from datetime import date

from src.policies.faiss_services import METADATA_FILE as FAISS_METADATA_FILE
from src.policies.metadata_services import load_metadata
from src.policies.schemas import PolicyDocument


def get_applicable_base_policy(
    policy_family: str,
    office: str,
    employment_type: str,
    policy_date: date,
) -> PolicyDocument:
    """
    Find the base policy version applicable to an employee
    on a particular date.

    Office addenda are excluded and resolved separately.
    """

    store = load_metadata()
    applicable_policies = []

    for document in store.documents:
        if document.document_type != "policy":
            continue

        if document.policy_family != policy_family:
            continue

        if office not in document.applies_to.offices:
            continue

        if employment_type not in document.applies_to.employment_types:
            continue

        if policy_date < document.effective_from:
            continue

        if document.effective_to is not None and policy_date >= document.effective_to:
            continue

        applicable_policies.append(document)

    if not applicable_policies:
        raise ValueError(
            f"No applicable policy found for family '{policy_family}', "
            f"office '{office}', employment type '{employment_type}', "
            f"and date '{policy_date}'."
        )

    if len(applicable_policies) > 1:
        raise ValueError(
            f"Multiple applicable base policies found for "
            f"'{policy_family}' on '{policy_date}'. "
            "Check policy metadata for overlapping effective dates."
        )

    return applicable_policies[0]


def get_applicable_office_addenda(
    base_policy: PolicyDocument,
    office: str,
    employment_type: str,
    policy_date: date,
) -> list[PolicyDocument]:
    """
    Find office addenda that amend the selected base policy
    and apply to the employee on the requested date.
    """

    store = load_metadata()
    applicable_addenda = []

    for document in store.documents:
        if document.document_type != "office_addendum":
            continue

        if document.amends is None:
            continue

        if document.amends.document_id != base_policy.document_id:
            continue

        if document.amends.version != base_policy.version:
            continue

        if office not in document.applies_to.offices:
            continue

        if employment_type not in document.applies_to.employment_types:
            continue

        if policy_date < document.effective_from:
            continue

        if document.effective_to is not None and policy_date >= document.effective_to:
            continue

        applicable_addenda.append(document)

    return applicable_addenda


def is_section_replaced(
    section: str,
    replaced_sections: list[str],
) -> bool:
    """
    Check whether a section is replaced by an office addendum.

    Replacing '2' also replaces '2.1', '2.2', etc.
    Replacing '2.1' does not replace '2.2'.
    """

    for replaced in replaced_sections:
        if section == replaced or section.startswith(replaced + "."):
            return True

    return False


def get_resolved_policy_sections(
    base_policy: PolicyDocument,
    addenda: list[PolicyDocument],
) -> dict[str, list[str]]:
    """
    Determine the exact sections available for retrieval
    using section identifiers stored in FAISS metadata.
    """

    if not FAISS_METADATA_FILE.exists():
        raise FileNotFoundError(
            f"FAISS chunk metadata file not found: {FAISS_METADATA_FILE}"
        )

    with open(FAISS_METADATA_FILE, "r", encoding="utf-8") as file:
        chunks = json.load(file)

    resolved_sections = {}

    # Get actual section identifiers from the selected base version.
    base_sections = {
        chunk["section"]
        for chunk in chunks
        if (
            chunk["document_id"] == base_policy.document_id
            and chunk["version"] == base_policy.version
        )
    }

    # Exclude sections replaced by applicable addenda.
    resolved_sections[base_policy.document_id] = sorted(
        section
        for section in base_sections
        if not any(
            is_section_replaced(
                section,
                addendum.amends.sections_replaced,
            )
            for addendum in addenda
            if addendum.amends is not None
        )
    )

    # Get actual section identifiers from each applicable addendum.
    for addendum in addenda:
        addendum_sections = {
            chunk["section"]
            for chunk in chunks
            if (
                chunk["document_id"] == addendum.document_id
                and chunk["version"] == addendum.version
            )
        }

        resolved_sections[addendum.document_id] = sorted(addendum_sections)

    return resolved_sections
