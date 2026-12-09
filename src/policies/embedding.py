
import logging

from openai import OpenAI

logger = logging.getLogger(__name__)

EMBEDDING_MODEL = "text-embedding-3-small"
EMBEDDING_BATCH_SIZE = 50


def generate_embeddings(chunks: list[dict]) -> list[dict]:
    """
    Generate OpenAI embeddings for policy chunks.

    Each returned chunk contains its original metadata
    and an additional embedding field.
    """
    if not chunks:
        logger.warning("No chunks provided for embedding.")
        return []

    client = OpenAI()

    embedded_chunks = []

    for start in range(0, len(chunks), EMBEDDING_BATCH_SIZE):
        batch = chunks[start:start + EMBEDDING_BATCH_SIZE]

        texts = [
            chunk["content"]
            for chunk in batch
        ]

        try:
            response = client.embeddings.create(
                model=EMBEDDING_MODEL,
                input=texts,
            )

            # Preserve the original order of chunks.
            for chunk, embedding_data in zip(batch, response.data):
                embedded_chunks.append({
                    **chunk,
                    "embedding": embedding_data.embedding,
                })

            logger.info(
                "Generated embeddings for batch %s-%s",
                start + 1,
                start + len(batch),
            )

        except Exception:
            logger.exception(
                "Failed to generate embeddings for batch starting at %s",
                start,
            )
            raise

    logger.info(
        "Successfully generated embeddings for %s chunks.",
        len(embedded_chunks),
    )

    return embedded_chunks
