import logging
from pathlib import Path

from src.policies.pdf_extractor import (
    extract_document_metadata,
    extract_pdf_text,
)
from src.policies.schemas import (
    PolicyAmendment,
    PolicyApplicability,
    PolicyDocument,
)

logger = logging.getLogger(__name__)


def build_policy_document(extracted: dict, file_path: str | Path) -> PolicyDocument:

    amends = None

    if extracted["amends_document_id"]:
        amends = PolicyAmendment(
            document_id=extracted["amends_document_id"],
            version=extracted["amends_version"],
            sections_replaced=extracted["sections_replaced"],
        )

    return PolicyDocument(
        document_id=extracted["document_id"],
        policy_family=extracted["policy_family"],
        document_type=extracted["document_type"],
        version=extracted["version"],
        effective_from=extracted["effective_from"],
        supersedes=extracted["supersedes"],
        applies_to=PolicyApplicability(
            offices=extracted["offices"], employment_types=["full_time", "contract"]
        ),
        sections=extracted["sections"],
        file_path=str(file_path),
        amends=amends,
    )


def prepare_policy_documents(documents_dir: str | Path) -> list[PolicyDocument]:
    """Extract and prepare metadata from all policy PDFs."""

    documents_dir = Path(documents_dir)

    if not documents_dir.exists():
        raise FileNotFoundError(f"Documents directory not found: {documents_dir}")

    pdf_files = sorted(documents_dir.glob("*.pdf"))

    if not pdf_files:
        raise ValueError("No PDF documents found")

    prepared_documents = []

    for pdf_path in pdf_files:
        logger.info("Processing policy PDF: %s", pdf_path.name)

        # Extract PDF text.
        text = extract_pdf_text(pdf_path)

        # Extract document metadata.
        extracted = extract_document_metadata(text)

        # Convert dictionary into a validated Pydantic object.
        document = build_policy_document(extracted, pdf_path)

        prepared_documents.append(document)

    # Register normal policies before their office addenda.
    # Within normal policies, process older versions first.
    prepared_documents.sort(
        key=lambda document: (
            document.document_type == "office_addendum",
            document.policy_family,
            document.effective_from,
        )
    )

    logger.info("Prepared %d policy documents", len(prepared_documents))

    return prepared_documents
