from pathlib import Path
import fitz  # PyMuPDF

DATA_DIR = Path("data")
OUTPUT_DIR = DATA_DIR / "extracted"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

pdf_files = [
    "CELEX_32016R0679_EN_TXT.pdf",
    "google_privacy_policy_en.pdf",
]

for filename in pdf_files:
    pdf_path = DATA_DIR / filename

    if not pdf_path.exists():
        print(f"ERROR: File not found: {pdf_path}")
        continue

    document = fitz.open(pdf_path)
    pages = []

    for page_number, page in enumerate(document, start=1):
        text = page.get_text("text")
        pages.append(f"\n\n--- PAGE {page_number} ---\n\n{text}")

    output_path = OUTPUT_DIR / f"{pdf_path.stem}.txt"
    output_path.write_text("\n".join(pages), encoding="utf-8")

    print(
        f"Extracted {filename}: "
        f"{len(document)} pages -> {output_path}"
    )

print("\nExtraction complete.")