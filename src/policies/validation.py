
from src.policies.schemas import PolicyDocument


def validate_document_relationships(
    document: PolicyDocument,
    existing_documents: list[PolicyDocument],
) -> None:
    """Validate policy version and addendum relationships."""

    if document.document_type == "policy":

        previous = None

        # Find the version being superseded.
        if document.supersedes:
            previous = next(
                (
                    item for item in existing_documents
                    if f"{item.document_id} {item.version}"
                    == document.supersedes
                ),
                None,
            )

            if previous is None:
                raise ValueError(
                    f"Superseded document not found: {document.supersedes}"
                )

            if previous.document_type != "policy":
                raise ValueError("A policy cannot supersede an addendum")

            if previous.document_id != document.document_id:
                raise ValueError("Cannot supersede a different policy document")

            if previous.policy_family != document.policy_family:
                raise ValueError(
                    "Superseded document belongs to another policy family"
                )

            if document.effective_from <= previous.effective_from:
                raise ValueError(
                    "New version must have a later effective date"
                )

            if (
                previous.effective_to is not None
                and previous.effective_to != document.effective_from
            ):
                raise ValueError(
                    "Superseded version already has a different end date"
                )

        # Check overlapping effective periods.
        for existing in existing_documents:

            if (
                existing.document_type != "policy"
                or existing.document_id != document.document_id
            ):
                continue

            existing_end = (
                document.effective_from
                if previous is not None and existing == previous
                else existing.effective_to
            )

            new_end = document.effective_to

            starts_before_existing_ends = (
                existing_end is None
                or document.effective_from < existing_end
            )

            starts_before_new_ends = (
                new_end is None
                or existing.effective_from < new_end
            )

            if starts_before_existing_ends and starts_before_new_ends:
                raise ValueError(
                    f"Policy version {existing.version} "
                    "has an overlapping effective period"
                )

    elif document.document_type == "office_addendum":

        if document.amends is None:
            raise ValueError("Office addendum must specify its target policy")

        target = next(
            (
                item for item in existing_documents
                if item.document_id == document.amends.document_id
                and item.version == document.amends.version
            ),
            None,
        )

        if target is None:
            raise ValueError(
                "The policy version referenced by the addendum does not exist"
            )

        if target.document_type != "policy":
            raise ValueError("An addendum must amend a normal policy")

        if target.policy_family != document.policy_family:
            raise ValueError(
                "Addendum and target policy belong to different families"
            )

        if not set(document.applies_to.offices).issubset(
            set(target.applies_to.offices)
        ):
            raise ValueError(
                "Addendum applies to offices not covered by its target policy"
            )

        if document.effective_from < target.effective_from:
            raise ValueError(
                "Addendum cannot become effective before its target policy"
            )

        if (
            target.effective_to is not None
            and document.effective_from >= target.effective_to
        ):
            raise ValueError(
                "Addendum cannot amend a policy version that is no longer effective"
            )

        if not document.amends.sections_replaced:
            raise ValueError(
                "Addendum must specify at least one replaced section"
            )

        # Validate exact section IDs, including subsections.
        target_sections = set(target.sections)

        for section in document.amends.sections_replaced:
            if section not in target_sections:
                raise ValueError(
                    f"Section {section} does not exist in the target policy"
                )
