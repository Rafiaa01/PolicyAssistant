
import re
from pathlib import Path

import tiktoken

from src.policies.pdf_extractor import extract_pdf_text

# Chunk configuration
CHUNK_SIZE = 500
CHUNK_OVERLAP = 75

# Tokenizer used by OpenAI embedding models
TOKENIZER = tiktoken.get_encoding("cl100k_base")


def split_into_sections(text: str) -> list[dict]:
    """
    Split extracted policy text into sections.

    Parent headings are included as context in subsection content.
    Section numbers and page information are preserved.
    """
    page_pattern = re.compile(r"--- PAGE (\d+) ---")

    parent_pattern = re.compile(
        r"^Section\s+(\d+(?:\.\d+)*)\s*[-:]\s*(.+)$",
        re.IGNORECASE,
    )

    subsection_pattern = re.compile(
        r"^(\d+(?:\.\d+)*)\s+(.+)$"
    )

    pages = page_pattern.split(text)

    sections = []

    current_page = None
    current_parent_number = None
    current_parent_title = None

    current_section = None
    current_lines = []

    def save_current_section():
        if current_section and current_lines:
            content = "\n".join(current_lines).strip()

            if content:
                parent_heading = ""

                if current_parent_number and current_parent_title:
                    parent_heading = (
                        f"Section {current_parent_number} "
                        f"- {current_parent_title}"
                    )

                if parent_heading and current_section != current_parent_number:
                    content = f"{parent_heading}\n\n{content}"

                sections.append({
                    "section": current_section,
                    "section_title": parent_heading,
                    "page": current_page,
                    "content": content,
                })

    for index in range(1, len(pages), 2):
        current_page = int(pages[index])
        page_text = pages[index + 1]

        for line in page_text.splitlines():
            line = line.strip()

            if not line:
                continue

            parent_match = parent_pattern.match(line)

            if parent_match:
                save_current_section()

                current_parent_number = parent_match.group(1)
                current_parent_title = parent_match.group(2).strip()

                current_section = current_parent_number
                current_lines = [line]

                continue

            subsection_match = subsection_pattern.match(line)

            if subsection_match:
                section_number = subsection_match.group(1)

                # Only treat it as a subsection when it belongs
                # to the current parent section.
                if (
                    current_parent_number
                    and section_number.startswith(current_parent_number + ".")
                ):
                    save_current_section()

                    current_section = section_number
                    current_lines = [line]

                    continue

            if current_section:
                current_lines.append(line)
    save_current_section()

    # Remove heading-only chunks.
    sections = [
        section
        for section in sections
        if section["content"].strip() != section["section_title"].strip()
    ]

    return sections

def split_text_with_overlap(
    text: str,
    chunk_size: int = CHUNK_SIZE,
    overlap: int = CHUNK_OVERLAP,
) -> list[str]:
    """
    Split text into token-based chunks with overlapping tokens.
    """
    if chunk_size <= 0:
        raise ValueError("chunk_size must be greater than zero")

    if overlap < 0 or overlap >= chunk_size:
        raise ValueError("overlap must be between 0 and chunk_size")

    tokens = TOKENIZER.encode(text)

    if len(tokens) <= chunk_size:
        return [text]

    chunks = []
    step = chunk_size - overlap

    for start in range(0, len(tokens), step):
        end = start + chunk_size
        chunk_tokens = tokens[start:end]

        if not chunk_tokens:
            break

        chunks.append(TOKENIZER.decode(chunk_tokens))

        if end >= len(tokens):
            break

    return chunks


def chunk_policy_document(
    file_path: str,
    document_id: str,
    version: str,
) -> list[dict]:
    """
    Extract a policy PDF and create section-aware,
    overlapping chunks with source metadata.
    """
    text = extract_pdf_text(file_path)
    sections = split_into_sections(text)

    chunks = []

    for section in sections:
        text_chunks = split_text_with_overlap(section["content"])

        for index, content in enumerate(text_chunks):
            chunks.append({
                "document_id": document_id,
                "version": version,
                "section": section["section"],
                "page": section["page"],
                "chunk_index": index,
                "token_count": len(TOKENIZER.encode(content)),
                "content": content,
                "source": Path(file_path).name,
            })

    return chunks
