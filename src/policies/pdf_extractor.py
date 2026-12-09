import logging
import re
from pathlib import Path

import pymupdf

logger = logging.getLogger(__name__)


def extract_pdf_text(file_path: str | Path) -> str:
    """Extract text from every page of a PDF."""

    file_path = Path(file_path)

    if not file_path.exists():
        raise FileNotFoundError(f"PDF not found: {file_path}")

    if file_path.suffix.lower() != ".pdf":
        raise ValueError("Only PDF files are supported")

    extracted_pages = []

    try:
        with pymupdf.open(file_path) as pdf:
            if len(pdf) == 0:
                raise ValueError("PDF contains no pages")

            for page_number, page in enumerate(pdf, start=1):
                page_text = page.get_text("text").strip()

                if page_text:
                    extracted_pages.append(f"--- PAGE {page_number} ---\n{page_text}")

    except Exception:
        logger.exception("Failed to extract PDF: %s", file_path.name)
        raise

    if not extracted_pages:
        raise ValueError(f"No readable text found in PDF: {file_path.name}")

    logger.info("PDF text extracted: %s", file_path.name)

    return "\n\n".join(extracted_pages)


def extract_document_metadata(text: str) -> dict:
    """Extract basic metadata fields from PDF text."""

    def find_field(pattern: str) -> str | None:
        match = re.search(pattern, text, flags=re.IGNORECASE | re.MULTILINE)
        return match.group(1).strip() if match else None

    document_id = find_field(r"Document ID:\s*([A-Z0-9-]+)")

    version = find_field(r"Version:\s*(v\d+)")

    effective_from = find_field(r"Effective from:\s*(\d{4}-\d{2}-\d{2})")

    supersedes = find_field(r"Supersedes:\s*(.+)")

    applies_to = find_field(r"Applies to:\s*(.+)")

    amends = find_field(r"Amends:\s*([A-Z0-9-]+)")

    if not all([document_id, version, effective_from, applies_to]):
        raise ValueError("Required metadata is missing from the PDF")

    # Identify document type.
    document_type = "office_addendum" if amends else "policy"

    # Identify policy family from the document ID.
    if document_id.startswith("HR-AL"):
        policy_family = "annual_leave"
    elif document_id.startswith("HR-SL"):
        policy_family = "sick_leave"
    elif document_id.startswith("HR-ATT"):
        policy_family = "attendance"
    elif document_id.startswith("HR-RW"):
        policy_family = "remote_work"
    elif document_id.startswith("HR-PL"):
        policy_family = "parental_leave"
    elif document_id.startswith("HR-BEN"):
        policy_family = "employee_benefits"
    else:
        raise ValueError(f"Unknown policy family for document: {document_id}")

    # Identify applicable offices.
    office_names = ["Karachi", "Lahore", "Dubai"]

    offices = [
        office for office in office_names if office.lower() in applies_to.lower()
    ]

    if "all offices" in applies_to.lower():
        offices = office_names

    if not offices:
        raise ValueError(f"Could not identify applicable offices: {applies_to}")

    # Extract section headings.
    sections = re.findall(
        r"^Section\s+(\d+)\s*[-–]", text, flags=re.IGNORECASE | re.MULTILINE
    )

    if not sections:
        raise ValueError("No policy sections found in PDF")
    
    # Extract sections replaced by an office addendum.
    sections_replaced = re.findall(
        r"^Section\s+\d+\s*[-–]\s*Replacement of .*?"
        r"Section\s+(\d+(?:\.\d+)?)",
        text,
        flags=re.IGNORECASE | re.MULTILINE,
    )
    # Extract amendment target version.
    amendment_version = None

    if amends:
        amendment_version = find_field(r"Amends:\s*[A-Z0-9-]+\s+(v\d+)")

        if not amendment_version:
            raise ValueError("Could not identify the version amended by this addendum")

    return {
        "document_id": document_id,
        "policy_family": policy_family,
        "document_type": document_type,
        "version": version,
        "effective_from": effective_from,
        "supersedes": (
            None if not supersedes or "none" in supersedes.lower() else supersedes
        ),
        "offices": offices,
        "amends_document_id": amends,
        "amends_version": amendment_version,
        "sections": sections,
        "sections_replaced": sections_replaced,
    }
