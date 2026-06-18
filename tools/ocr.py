import os
import tempfile
from pypdf import PdfReader, PdfWriter
from pdf2image import convert_from_path


def ocr_pdf(input_path: str, output_path: str, lang: str = "eng", dpi: int = 200) -> str:
    """
    Apply OCR to a PDF to make it searchable.

    Requires the Poppler binaries for page rendering and Tesseract for OCR.

    Args:
        input_path: Path to input PDF
        output_path: Path to output OCR'd PDF
        lang: Tesseract language code (default "eng")
        dpi: Resolution for rendering pages before OCR

    Returns:
        Path to output PDF
    """
    try:
        import pytesseract
        from PIL import Image
    except ImportError:
        raise RuntimeError(
            "pytesseract is not installed. Run: pip install pytesseract\n"
            "Also install the Tesseract binary from: "
            "https://github.com/UB-Mannheim/tesseract/wiki"
        )

    try:
        pytesseract.get_tesseract_version()
    except pytesseract.TesseractNotFoundError:
        raise RuntimeError(
            "Tesseract binary not found. Install it from: "
            "https://github.com/UB-Mannheim/tesseract/wiki\n"
            "Then add its folder to your PATH (e.g., C:\\Program Files\\Tesseract-OCR)."
        )

    poppler_path = os.environ.get("POPPLER_PATH")
    pages_pil = convert_from_path(input_path, dpi=dpi, poppler_path=poppler_path)

    temp_dir = tempfile.mkdtemp()
    page_pdfs = []

    try:
        for i, pil_img in enumerate(pages_pil):
            img_path = os.path.join(temp_dir, f"page_{i}.png")
            pil_img.save(img_path)

            img = Image.open(img_path)
            ocr_pdf_bytes = pytesseract.image_to_pdf_or_hocr(img, extension="pdf")

            page_pdf_path = os.path.join(temp_dir, f"page_{i}_ocr.pdf")
            with open(page_pdf_path, "wb") as f:
                f.write(ocr_pdf_bytes)

            page_pdfs.append(page_pdf_path)

        writer = PdfWriter()
        for page_pdf_path in page_pdfs:
            reader = PdfReader(page_pdf_path)
            for page in reader.pages:
                writer.add_page(page)

        with open(output_path, "wb") as f:
            writer.write(f)

    finally:
        import shutil
        shutil.rmtree(temp_dir, ignore_errors=True)

    return output_path
