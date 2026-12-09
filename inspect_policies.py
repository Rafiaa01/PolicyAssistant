
from pathlib import Path

import pymupdf

BASE_DIR = Path(__file__).resolve().parent
DOCUMENTS_DIR = BASE_DIR / "documents"
EVIDENCE_DIR = BASE_DIR / "evidence"

EVIDENCE_DIR.mkdir(exist_ok=True)

def inspect_policies():
    pdf_files = sorted(DOCUMENTS_DIR.glob("*.pdf"))
    report_path = EVIDENCE_DIR / "extracted_policies.txt"

    print(f"Total PDF documents found: {len(pdf_files)}")

    if not pdf_files:
        print("No PDF documents found.")
        return

    with open(report_path, "w", encoding="utf-8") as report:
        for pdf_path in pdf_files:
            print(f"Extracting: {pdf_path.name}")

            report.write("\n" + "=" * 80 + "\n")
            report.write(f"FILE: {pdf_path.name}\n")
            report.write("=" * 80 + "\n")

            try:
                with pymupdf.open(pdf_path) as pdf:
                    report.write(f"TOTAL PAGES: {len(pdf)}\n\n")

                    for page_number, page in enumerate(pdf, start=1):
                        text = page.get_text("text")

                        report.write(
                            f"\n--- PAGE {page_number} ---\n"
                        )
                        report.write(text)
                        report.write("\n")

            except Exception as error:  # noqa: BLE001
                report.write(f"ERROR: {error}\n")
                print(f"Error: {error}")

    print("\nExtraction completed successfully.")
    print(f"Report saved at: {report_path}")

if __name__ == "__main__":
    inspect_policies()
