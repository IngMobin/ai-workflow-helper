import os
import shutil
import argparse
from pathlib import Path
import fitz  # PyMuPDF


def get_file_size_mb(file_path: Path) -> float:
    return file_path.stat().st_size / (1024 * 1024)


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


def extract_metadata(file_path: Path) -> dict:
    """Extracts basic metadata and page count from a PDF."""
    doc = fitz.open(file_path)
    meta = {
        "filename": file_path.name,
        "pages": len(doc),
        "size_mb": round(get_file_size_mb(file_path), 2),
        "title": doc.metadata.get("title") or "Untitled",
        "author": doc.metadata.get("author") or "Unknown",
    }
    doc.close()
    return meta


def process_folder(source_dir: str, output_dir: str, max_mb: float = 19.0):
    src = Path(source_dir)
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)

    for pdf_file in src.glob("*.pdf"):
        meta = extract_metadata(pdf_file)
        target_path = out / pdf_file.name
        success = compress_pdf(pdf_file, target_path, max_mb=max_mb)
        status = "OK" if success else "EXCEEDS_LIMIT"
        final_size = round(get_file_size_mb(target_path), 2) if target_path.exists() else meta["size_mb"]
        print(f"[{status}] {meta['filename']} | Pages: {meta['pages']} | {meta['size_mb']} MB -> {final_size} MB")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Batch compress and organize PDFs under a strict MB ceiling.")
    parser.add_argument("--input", required=True, help="Input folder containing PDFs")
    parser.add_argument("--output", default="./processed_pdfs", help="Output folder for processed PDFs")
    parser.add_argument("--max-mb", type=float, default=19.0, help="Maximum file size in MB (default: 19.0)")
    args = parser.parse_args()

    process_folder(args.input, args.output, args.max_mb)
