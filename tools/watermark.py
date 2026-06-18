import io
from pypdf import PdfReader, PdfWriter
from reportlab.pdfgen import canvas as rl_canvas
from reportlab.lib.colors import Color


def add_watermark(
    input_path: str,
    output_path: str,
    text: str,
    opacity: float = 0.3,
    font_size: float = 48,
    color: tuple = (0.5, 0.5, 0.5),
    angle: float = 45,
) -> str:
    """
    Add a diagonal text watermark to all pages of a PDF.

    Args:
        input_path: Path to input PDF
        output_path: Path to output PDF
        text: Watermark text
        opacity: Opacity from 0.0 (transparent) to 1.0 (opaque)
        font_size: Font size in points
        color: RGB color tuple (0.0-1.0 range)
        angle: Rotation angle in degrees

    Returns:
        Path to output PDF
    """
    reader = PdfReader(input_path)
    writer = PdfWriter()

    for pg in reader.pages:
        mb = pg.mediabox
        page_w = float(mb.width)
        page_h = float(mb.height)

        buf = io.BytesIO()
        c = rl_canvas.Canvas(buf, pagesize=(page_w, page_h))
        c.saveState()
        r, g, b = color
        c.setFillColor(Color(r, g, b, alpha=opacity))
        c.setFont("Helvetica-Bold", font_size)
        c.translate(page_w / 2, page_h / 2)
        c.rotate(angle)
        c.drawCentredString(0, 0, text)
        c.restoreState()
        c.save()

        buf.seek(0)
        overlay_page = PdfReader(buf).pages[0]
        pg.merge_page(overlay_page)
        writer.add_page(pg)

    with open(output_path, "wb") as f:
        writer.write(f)

    return output_path
