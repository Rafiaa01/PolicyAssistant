import json
import logging
from pathlib import Path

import faiss
import numpy as np

from src.policies.embedding import generate_embeddings

logger = logging.getLogger(__name__)

BASE_DIR = Path(__file__).resolve().parents[2]
FAISS_DIR = BASE_DIR / "data" / "faiss"

INDEX_FILE = FAISS_DIR / "policies.index"
METADATA_FILE = FAISS_DIR / "chunks_metadata.json"

EMBEDDING_DIMENSION = 1536


def build_faiss_index(embedded_chunks: list[dict]) -> int:
    """
    Build and save a FAISS index from embedded policy chunks.
    """

    if not embedded_chunks:
        raise ValueError("No embedded chunks provided.")

    vectors = []
    metadata = []

    for chunk in embedded_chunks:
        if "embedding" not in chunk:
            raise ValueError("A chunk is missing its embedding.")

        vector = np.asarray(chunk["embedding"], dtype=np.float32)

        if vector.shape != (EMBEDDING_DIMENSION,):
            raise ValueError(
                f"Invalid embedding dimension: {vector.shape}. "
                f"Expected ({EMBEDDING_DIMENSION},)."
            )

        vectors.append(vector)

        metadata.append(
            {key: value for key, value in chunk.items() if key != "embedding"}
        )

    vectors = np.vstack(vectors)

    # Normalize vectors for cosine similarity.
    faiss.normalize_L2(vectors)

    # Inner product on normalized vectors = cosine similarity.
    index = faiss.IndexFlatIP(EMBEDDING_DIMENSION)
    index.add(vectors)

    FAISS_DIR.mkdir(parents=True, exist_ok=True)

    faiss.write_index(index, str(INDEX_FILE))

    with METADATA_FILE.open("w", encoding="utf-8") as file:
        json.dump(metadata, file, indent=4, ensure_ascii=False)

    logger.info(
        "FAISS index built successfully with %s vectors.",
        index.ntotal,
    )

    return index.ntotal


def search_policy_chunks(
    query: str,
    top_k: int = 5,
    allowed_document_ids: list[str] | None = None,
    allowed_document_versions: list[tuple[str, str]] | None = None,
    allowed_sections: dict[str, list[str]] | None = None,
    mandatory_sections: dict[str, list[str]] | None = None,
) -> list[dict]:
    """
    Search policy chunks using cosine similarity.

    Optional filters:
    - allowed_document_ids:
        Only search selected policy documents.

    - allowed_document_versions:
        Only search exact document ID and version combinations.

    - allowed_sections:
        Map document IDs to their permitted sections.

    - mandatory_sections:
        Map document IDs to sections that must be included
        regardless of their similarity ranking.
    """

    if not query or not query.strip():
        raise ValueError("Search query cannot be empty.")

    if top_k <= 0:
        raise ValueError("top_k must be greater than zero.")

    # Prevent accidental unrestricted retrieval when a scope
    # has been explicitly provided but contains no usable documents.
    if allowed_document_ids is not None and not allowed_document_ids:
        return []

    if allowed_document_versions is not None and not allowed_document_versions:
        return []

    if allowed_sections is not None:
        if not allowed_sections or not any(allowed_sections.values()):
            return []

    if not INDEX_FILE.exists():
        raise FileNotFoundError(f"FAISS index not found: {INDEX_FILE}")

    if not METADATA_FILE.exists():
        raise FileNotFoundError(f"Chunk metadata not found: {METADATA_FILE}")

    # Load FAISS index.
    index = faiss.read_index(str(INDEX_FILE))

    # Load corresponding chunk metadata.
    with METADATA_FILE.open("r", encoding="utf-8") as file:
        metadata = json.load(file)

    if index.ntotal != len(metadata):
        raise ValueError(
            "FAISS index and metadata are inconsistent. "
            f"Vectors: {index.ntotal}, metadata: {len(metadata)}."
        )

    if index.ntotal == 0:
        return []

    # Generate embedding for the user's question.
    embedded_query = generate_embeddings([{"content": query.strip()}])

    query_vector = np.asarray(
        [embedded_query[0]["embedding"]],
        dtype=np.float32,
    )

    if query_vector.shape != (1, EMBEDDING_DIMENSION):
        raise ValueError("Invalid query embedding dimensions.")

    # Normalize query vector for cosine similarity.
    faiss.normalize_L2(query_vector)

    # Search all vectors before applying policy filters.
    scores, indices = index.search(
        query_vector,
        index.ntotal,
    )

    allowed_ids = (
        set(allowed_document_ids) if allowed_document_ids is not None else None
    )

    allowed_versions = (
        set(allowed_document_versions)
        if allowed_document_versions is not None
        else None
    )

    mandatory_section_map = mandatory_sections or {}

    # Apply scope filters and retain similarity scores.
    scoped_results = []

    for score, idx in zip(scores[0], indices[0]):
        if idx < 0:
            continue

        chunk = metadata[int(idx)]

        document_id = chunk.get("document_id")
        version = chunk.get("version")
        section = chunk.get("section")

        if allowed_ids is not None and document_id not in allowed_ids:
            continue

        if (
            allowed_versions is not None
            and (document_id, version) not in allowed_versions
        ):
            continue

        if allowed_sections is not None:
            permitted_sections = allowed_sections.get(document_id, [])

            if section not in permitted_sections:
                continue

        scoped_results.append(
            {
                **chunk,
                "similarity_score": float(score),
            }
        )

    # Select mandatory sections first.
    mandatory_results = [
        result
        for result in scoped_results
        if result["section"] in mandatory_section_map.get(result["document_id"], [])
    ]

    # Fill remaining slots using similarity-ranked results.
    selected_results = list(mandatory_results)
    selected_keys = {
        (
            result["document_id"],
            result["version"],
            result["section"],
            result.get("chunk_index"),
        )
        for result in selected_results
    }

    for result in scoped_results:
        if len(selected_results) >= top_k + len(mandatory_results):
            break

        result_key = (
            result["document_id"],
            result["version"],
            result["section"],
            result.get("chunk_index"),
        )

        if result_key in selected_keys:
            continue

        selected_results.append(result)
        selected_keys.add(result_key)

    logger.info(
        "Retrieved %s policy chunks, including %s mandatory chunks.",
        len(selected_results),
        len(mandatory_results),
    )

    return selected_results
