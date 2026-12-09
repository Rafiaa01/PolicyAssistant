from src.policies.ingestion import prepare_policy_documents
from src.policies.chunking import chunk_policy_document


def main():
    documents = prepare_policy_documents("documents")

    total_chunks = 0

    for document in documents:
        chunks = chunk_policy_document(
            file_path=document.file_path,
            document_id=document.document_id,
            version=document.version,
        )

        total_chunks += len(chunks)

        print(f"\n{'=' * 60}")
        print(f"Document: {document.document_id} {document.version}")
        print(f"Chunks: {len(chunks)}")
        print("=" * 60)

        for chunk in chunks:
            print(f"\nSection: {chunk['section']} | Page: {chunk['page']}")
            print(f"Content: {chunk['content'][:250]}")

    print(f"\nTotal documents: {len(documents)}")
    print(f"Total chunks: {total_chunks}")


if __name__ == "__main__":
    main()
