from src.policies.ingestion import prepare_policy_documents
from src.policies.metadata_services import register_policies


def main():
    documents = prepare_policy_documents("documents")

    print(f"Extracted {len(documents)} policy documents.")

    for document in documents:
        print(f"{document.document_id} | {document.version} | {document.document_type}")

    register_policies(documents)

    print("\nAll policy documents registered successfully.")


if __name__ == "__main__":
    main()
