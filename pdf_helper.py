import json
import shutil
import argparse
from pathlib import Path
from datetime import datetime
import fitz  # PyMuPDF


CATEGORY_KEYWORDS = {
    "Antraege": ["antrag", "ansuchen", "formular", "bewilligung", "förderbewilligung"],
    "Bescheide": ["bescheid", "mitteilung", "entscheidung", "rechtsmittel"],
    "Ausweise": ["reisepass", "personalausweis", "aufenthaltstitel", "meldezettel", "geboren am"],
    "Medizinisch": ["befund", "arztbrief", "diagnose", "krankenhaus", "ambulanz"],
    "Rechnungen": ["rechnung", "zahlungsbeleg", "iban", "rechnungsnummer", "betrag"],
}


def get_file_size_mb(file_path: Path) -> float:
    return file_path.stat().st_size / (1024 * 1024)


def detect_category(doc: fitz.Document) -> str:
    """Classifies document category based on extracted text from the first 3 pages."""
    sample_text = ""
    for page_num in range(min(3, len(doc))):
        sample_text += doc[page_num].get_text("text").lower() + " "

    best_category = "Sonstiges"
    highest_hits = 0

    for category, keywords in CATEGORY_KEYWORDS.items():
        hits = sum(1 for kw in keywords if kw in sample_text)
        if hits > highest_hits:
            highest_hits = hits
            best_category = category

    return best_category


def compress_pdf(input_path: Path, output_path: Path, max_mb: float = 19.0) -> bool:
    """Compresses a PDF by downsampling embedded images until it fits under max_mb."""
    if get_file_size_mb(input_path) <= max_mb:
        shutil.copy2(input_path, output_path)
        return True

    for dpi in (150, 120, 96, 72):
        doc = fitz.open(input_path)
        for page in doc:
            for img in page.get_images(full=True):
                xref = img[0]
                base_image = doc.extract_image(xref)
                if base_image["width"] > 1200 or base_image["height"] > 1200:
                    pix = fitz.Pixmap(doc, xref)
                    if pix.n - pix.alpha > 3:
                        pix = fitz.Pixmap(fitz.csRGB, pix)
                    scale = dpi / 200.0
                    new_w = max(1, int(pix.width * scale))
                    new_h = max(1, int(pix.height * scale))
                    pix_scaled = fitz.Pixmap(pix, new_w, new_h)
                    page.replace_image(xref, pixmap=pix_scaled)

        doc.save(output_path, garbage=4, deflate=True, clean=True)
        doc.close()

        if get_file_size_mb(output_path) <= max_mb:
            return True

    return False


def analyze_pdf(file_path: Path) -> dict:
    """Extracts metadata, page count, and auto-detected category."""
    doc = fitz.open(file_path)
    category = detect_category(doc)
    meta = {
        "filename": file_path.name,
        "category": category,
        "pages": len(doc),
        "original_size_mb": round(get_file_size_mb(file_path), 2),
        "title": doc.metadata.get("title") or "Untitled",
        "author": doc.metadata.get("author") or "Unknown",
    }
    doc.close()
    return meta


def process_folder(source_dir: str, output_dir: str, max_mb: float = 19.0, sort_by_category: bool = False):
    src = Path(source_dir)
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)

    results = []
    pdf_files = list(src.glob("*.pdf"))

    if not pdf_files:
        print(f"No PDF files found in {src}")
        return

    for pdf_file in pdf_files:
        meta = analyze_pdf(pdf_file)
        target_folder = out / meta["category"] if sort_by_category else out
        target_folder.mkdir(parents=True, exist_ok=True)

        target_path = target_folder / pdf_file.name
        success = compress_pdf(pdf_file, target_path, max_mb=max_mb)

        final_size = round(get_file_size_mb(target_path), 2) if target_path.exists() else meta["original_size_mb"]
        meta["compressed_size_mb"] = final_size
        meta["within_limit"] = success
        meta["output_path"] = str(target_path)
        results.append(meta)

        status = "OK" if success else "EXCEEDS_LIMIT"
        print(
            f"[{status}] {meta['filename']} -> Category: {meta['category']} | "
            f"Pages: {meta['pages']} | {meta['original_size_mb']} MB -> {final_size} MB"
        )

    report_path = out / "workflow_report.json"
    with open(report_path, "w", encoding="utf-8") as f:
        json.dump(
            {
                "processed_at": datetime.now().isoformat(),
                "max_limit_mb": max_mb,
                "total_files": len(results),
                "files": results,
            },
            f,
            indent=2,
            ensure_ascii=False,
        )
    print(f"\nSummary report saved to: {report_path}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Batch compress, classify, and organize PDFs under a strict MB ceiling."
    )
    parser.add_argument("--input", required=True, help="Input folder containing PDFs")
    parser.add_argument("--output", default="./processed_pdfs", help="Output folder for processed PDFs")
    parser.add_argument("--max-mb", type=float, default=19.0, help="Maximum file size in MB (default: 19.0)")
    parser.add_argument(
        "--sort",
        action="store_true",
        help="Automatically sort PDFs into subfolders by detected document category",
    )
    args = parser.parse_args()

    process_folder(args.input, args.output, args.max_mb, sort_by_category=args.sort)
