import logging
from pathlib import Path

from src.policies.chunking import chunk_policy_document
from src.policies.embedding import generate_embeddings
from src.policies.faiss_services import build_faiss_index
from src.policies.metadata_services import load_metadata

logger = logging.getLogger(__name__)

BASE_DIR = Path(__file__).resolve().parents[2]


def build_policy_index() -> int:
    """
    Build the complete FAISS index from all registered policy PDFs.
    """

    store = load_metadata()

    if not store.documents:
        raise ValueError("No registered policies found.")

    all_chunks = []

    for document in store.documents:
        pdf_path = BASE_DIR / document.file_path

        if not pdf_path.exists():
            raise FileNotFoundError(f"Policy PDF not found: {pdf_path}")

        logger.info(
            "Processing policy: %s version %s",
            document.document_id,
            document.version,
        )

        chunks = chunk_policy_document(
            str(pdf_path),
            document.document_id,
            document.version,
        )

        all_chunks.extend(chunks)

        logger.info(
            "Generated %s chunks for %s version %s",
            len(chunks),
            document.document_id,
            document.version,
        )

    if not all_chunks:
        raise ValueError("No policy chunks were generated.")

    logger.info("Total policy chunks: %s", len(all_chunks))

    embedded_chunks = generate_embeddings(all_chunks)

    logger.info(
        "Total embedded chunks: %s",
        len(embedded_chunks),
    )

    indexed_count = build_faiss_index(embedded_chunks)

    logger.info(
        "Policy FAISS index built with %s vectors.",
        indexed_count,
    )

    return indexed_count
