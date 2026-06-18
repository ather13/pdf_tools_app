import io
from pypdf import PdfReader, PdfWriter
from reportlab.pdfgen import canvas as rl_canvas


def annotate_pdf(
    input_path: str,
    output_path: str,
    page_number: int,
    text: str,
    x: float,
    y: float,
    font_size: float = 12,
    color: tuple = (0, 0, 0),
) -> str:
    """
    Add text annotation to a PDF page.

    Args:
        input_path: Path to input PDF
        output_path: Path to output PDF
        page_number: 1-based page number to annotate
        text: Text to add
        x: X coordinate in points (from left)
        y: Y coordinate in points (from top)
        font_size: Font size in points
        color: RGB color tuple (0.0-1.0 range)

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
    r, g, b = color
    c.setFillColorRGB(r, g, b)
    c.setFont("Helvetica", font_size)
    c.drawString(x, page_h - y, text)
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
