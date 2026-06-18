import pikepdf
from pypdf import PdfReader


def redact_pdf(
    input_path: str,
    output_path: str,
    redactions: list[dict],
    fill_color: tuple = (0, 0, 0),
) -> str:
    """
    Apply visual redactions (blackout boxes) to specified areas of a PDF.

    Draws filled rectangles over the specified areas. This is a visual redaction —
    the underlying text bytes in the PDF stream are not removed. For
    security-critical use cases, verify that sensitive content cannot be extracted
    from the output file.

    Args:
        input_path: Path to input PDF
        output_path: Path to output PDF
        redactions: List of dicts with keys: "page" (1-based), "x0", "y0", "x1", "y1" (in points)
        fill_color: RGB color tuple (0.0-1.0 range) for redaction boxes

    Returns:
        Path to output PDF
    """
    # Get page count for validation
    page_count = len(PdfReader(input_path).pages)

    # Group redactions by page
    redactions_by_page: dict[int, list] = {}
    for red in redactions:
        page_num = red.get("page")
        if page_num < 1 or page_num > page_count:
            raise ValueError(f"Page {page_num} is out of range (PDF has {page_count} pages)")
        redactions_by_page.setdefault(page_num, []).append(red)

    r_fill, g_fill, b_fill = fill_color

    with pikepdf.open(input_path) as pdf:
        for page_num, page_reds in redactions_by_page.items():
            page = pdf.pages[page_num - 1]
            mb = page.mediabox
            page_h = float(mb[3]) - float(mb[1])

            stream_parts = [f"q {r_fill:.4f} {g_fill:.4f} {b_fill:.4f} rg"]
            for red in page_reds:
                x0 = red["x0"]
                y0_top = red["y0"]
                x1 = red["x1"]
                y1_top = red["y1"]
                # Convert from top-left origin to PDF bottom-left origin
                rl_y = page_h - y1_top
                w = x1 - x0
                h = y1_top - y0_top
                stream_parts.append(f"{x0:.4f} {rl_y:.4f} {w:.4f} {h:.4f} re f")
            stream_parts.append("Q")

            rect_stream = pikepdf.Stream(pdf, ("\n".join(stream_parts) + "\n").encode())
            existing = page.obj.get("/Contents")
            if existing is None:
                page.obj["/Contents"] = rect_stream
            elif isinstance(existing, pikepdf.Array):
                existing.append(rect_stream)
            else:
                page.obj["/Contents"] = pikepdf.Array([existing, rect_stream])

        pdf.save(output_path)

    return output_path
