import json
import logging
from pathlib import Path

from src.policies.schemas import PolicyDocument, PolicyMetadataStore
from src.policies.validation import validate_document_relationships

logger = logging.getLogger(__name__)

BASE_DIR = Path(__file__).resolve().parents[2]
METADATA_FILE = BASE_DIR / "data" / "policies.json"


def load_metadata() -> PolicyMetadataStore:
    """Load and validate policy metadata from JSON."""

    if not METADATA_FILE.exists():
        return PolicyMetadataStore()

    try:
        with open(METADATA_FILE, "r", encoding="utf-8") as file:
            data = json.load(file)

        return PolicyMetadataStore(**data)

    except (json.JSONDecodeError, ValueError):
        logger.exception("Failed to load policy metadata")
        raise


def save_metadata(metadata: PolicyMetadataStore) -> None:
    """Save metadata safely using a temporary file."""

    METADATA_FILE.parent.mkdir(parents=True, exist_ok=True)

    temp_file = METADATA_FILE.with_suffix(".tmp")

    with open(temp_file, "w", encoding="utf-8") as file:
        json.dump(metadata.model_dump(mode="json"), file, indent=4)

    temp_file.replace(METADATA_FILE)

    logger.info("Policy metadata saved successfully")


def register_policies(documents: list[PolicyDocument]) -> None:
    """Validate and register multiple policy documents as one batch."""
    if not documents:
        raise ValueError("No policy documents provided for registration")

    metadata = load_metadata()

    # Work on a copy so failed registration cannot modify active metadata.
    updated_metadata = metadata.model_copy(deep=True)

    for document in documents:
        # Prevent duplicate registration.
        for existing in updated_metadata.documents:
            if (
                existing.document_id == document.document_id
                and existing.version == document.version
            ):
                raise ValueError(
                    f"Policy {document.document_id} "
                    f"{document.version} is already registered"
                )

        # Validate relationships before modifying metadata.
        validate_document_relationships(document, updated_metadata.documents)

        # Close the superseded version.
        if document.document_type == "policy" and document.supersedes:
            previous = next(
                item
                for item in updated_metadata.documents
                if f"{item.document_id} {item.version}" == document.supersedes
            )

            previous.effective_to = document.effective_from

        updated_metadata.documents.append(document)

    # Save only after every document passes validation.
    save_metadata(updated_metadata)

    logger.info("Successfully registered %d policy documents", len(documents))


def register_policy(document: PolicyDocument) -> None:
    """Register a single policy document."""

    register_policies([document])
