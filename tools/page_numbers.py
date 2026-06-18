import io
from pypdf import PdfReader, PdfWriter
from reportlab.pdfgen import canvas as rl_canvas


def add_page_numbers(
    input_path: str,
    output_path: str,
    position: str = "bottom-center",
    font_size: float = 10,
    start_number: int = 1,
) -> str:
    """
    Add page numbers to all pages of a PDF.

    Args:
        input_path: Path to input PDF
        output_path: Path to output PDF
        position: Position of page number ("bottom-center", "bottom-right", "bottom-left", "top-center")
        font_size: Font size in points
        start_number: Starting page number (default 1)

    Returns:
        Path to output PDF
    """
    reader = PdfReader(input_path)
    writer = PdfWriter()

    for i, pg in enumerate(reader.pages):
        mb = pg.mediabox
        page_w = float(mb.width)
        page_h = float(mb.height)
        page_num_str = str(i + start_number)

        # Calculate position (fitz coords: y from top; reportlab: y from bottom)
        if position == "bottom-center":
            x = page_w / 2
            y_from_top = page_h - 30
        elif position == "bottom-right":
            x = page_w - 40
            y_from_top = page_h - 30
        elif position == "bottom-left":
            x = 20
            y_from_top = page_h - 30
        elif position == "top-center":
            x = page_w / 2
            y_from_top = 20
        else:
            raise ValueError(
                f"Unknown position: {position}. Use 'bottom-center', 'bottom-right', 'bottom-left', or 'top-center'"
            )

        buf = io.BytesIO()
        c = rl_canvas.Canvas(buf, pagesize=(page_w, page_h))
        c.setFont("Helvetica", font_size)
        c.drawString(x, page_h - y_from_top, page_num_str)
        c.save()

        buf.seek(0)
        overlay_page = PdfReader(buf).pages[0]
        pg.merge_page(overlay_page)
        writer.add_page(pg)

    with open(output_path, "wb") as f:
        writer.write(f)

    return output_path
