import io
from pypdf import PdfReader, PdfWriter
from reportlab.pdfgen import canvas as rl_canvas


def sign_pdf(
    input_path: str,
    output_path: str,
    signature_image_path: str,
    page_number: int,
    x: float,
    y: float,
    width: float = 150,
    height: float = 75,
) -> str:
    """
    Add a signature image to a PDF page.

    Args:
        input_path: Path to input PDF
        output_path: Path to output PDF
        signature_image_path: Path to signature image (PNG, JPEG, etc.)
        page_number: 1-based page number to sign
        x: X coordinate in points (from left) for top-left corner
        y: Y coordinate in points (from top) for top-left corner
        width: Width of signature in points
        height: Height of signature in points

    Returns:
        Path to output PDF
    """
    reader = PdfReader(input_path)

    if page_number < 1 or page_number > len(reader.pages):
        raise ValueError(f"Page {page_number} is out of range (PDF has {len(reader.pages)} pages)")

    target_page = reader.pages[page_number - 1]
    mb = target_page.mediabox
    page_w = float(mb.width)
    page_h = float(mb.height)

    # Build overlay: fitz y is from top; reportlab y is from bottom
    buf = io.BytesIO()
    c = rl_canvas.Canvas(buf, pagesize=(page_w, page_h))
    rl_y = page_h - y - height
    c.drawImage(signature_image_path, x, rl_y, width=width, height=height, mask="auto")
    c.save()

    buf.seek(0)
    overlay_page = PdfReader(buf).pages[0]

    writer = PdfWriter()
    for i, pg in enumerate(reader.pages):
        if i == page_number - 1:
            pg.merge_page(overlay_page)
        writer.add_page(pg)

    with open(output_path, "wb") as f:
        writer.write(f)

    return output_path
