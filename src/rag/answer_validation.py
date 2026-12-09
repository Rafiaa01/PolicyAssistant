import re

# Matches each citation independently, including citations on separate lines.
CITATION_PATTERN = re.compile(
    r"Document:\s*([^,\]\r\n]+),\s*"
    r"Version:\s*([^,\]\r\n]+),\s*"
    r"Section:\s*([^\]\);\r\n]+)"
)


def validate_answer_citations(
    answer: str,
    retrieved_chunks: list[dict],
) -> dict:
    """
    Validate citations in an LLM-generated policy answer.

    Checks:
    - Answer is not empty.
    - At least one citation exists.
    - Every cited document ID, version, and section
      exists in the retrieved chunks.
    """

    errors = []

    if not answer or not answer.strip():
        return {
            "is_valid": False,
            "errors": ["Generated answer is empty."],
            "citations": [],
        }

    if not retrieved_chunks:
        return {
            "is_valid": False,
            "errors": ["No retrieved policy chunks were provided."],
            "citations": [],
        }

    matches = CITATION_PATTERN.findall(answer)

    if not matches:
        return {
            "is_valid": False,
            "errors": ["Answer does not contain any valid policy citations."],
            "citations": [],
        }

    valid_sources = {
        (
            chunk["document_id"],
            chunk["version"],
            chunk["section"],
        )
        for chunk in retrieved_chunks
    }

    validated_citations = []

    for document_id, version, section in matches:
        citation = (
            document_id.strip(),
            version.strip(),
            section.strip(),
        )

        if citation not in valid_sources:
            errors.append(
                f"Invalid citation: Document '{citation[0]}', "
                f"Version '{citation[1]}', Section '{citation[2]}' "
                "was not found in the retrieved chunks."
            )
        else:
            validated_citations.append(
                {
                    "document_id": citation[0],
                    "version": citation[1],
                    "section": citation[2],
                }
            )

    return {
        "is_valid": len(errors) == 0,
        "errors": errors,
        "citations": validated_citations,
    }
