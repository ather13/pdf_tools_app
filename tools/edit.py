import io
import os
import pdfplumber
import pikepdf
from pdf2image import convert_from_path
from pypdf import PdfReader, PdfWriter
from reportlab.pdfgen import canvas as rl_canvas


def render_page_png(input_path: str, page_index: int, dpi: int = 150):
    """
    Render a single PDF page to a PNG image for display in the editor.

    Requires the Poppler binaries to be installed and available on PATH
    (or set the POPPLER_PATH environment variable).

    Args:
        input_path: Path to the source PDF.
        page_index: 0-based page index to render.
        dpi: Render resolution. The zoom factor is dpi / 72.

    Returns:
        Tuple of (png_bytes, width_px, height_px, zoom). ``zoom`` is the factor
        used to convert image pixels back to PDF points: pdf_point = pixel / zoom.
    """
    if not os.path.exists(input_path):
        raise FileNotFoundError(f"File not found: {input_path}")

    total = len(PdfReader(input_path).pages)
    if page_index < 0 or page_index >= total:
        raise ValueError(f"Page index {page_index} out of range (PDF has {total} pages)")

    poppler_path = os.environ.get("POPPLER_PATH")
    pages = convert_from_path(
        input_path,
        dpi=dpi,
        first_page=page_index + 1,
        last_page=page_index + 1,
        poppler_path=poppler_path,
    )
    img = pages[0]
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    zoom = dpi / 72.0
    return buf.getvalue(), img.width, img.height, zoom


def page_count(input_path: str) -> int:
    """Return the number of pages in the PDF."""
    if not os.path.exists(input_path):
        raise FileNotFoundError(f"File not found: {input_path}")
    return len(PdfReader(input_path).pages)


def get_page_text_lines(input_path: str, page_index: int) -> list[dict]:
    """
    Extract text lines (with positions) from a page, for the
    "edit existing text" picker.

    Returns:
        List of {"text": str, "bbox": (x0, y0, x1, y1), "size": float}, one per
        non-empty line, in reading order. Coordinates are in PDF points,
        top-left origin (y increases downward).
    """
    if not os.path.exists(input_path):
        raise FileNotFoundError(f"File not found: {input_path}")

    with pdfplumber.open(input_path) as pdf:
        if page_index < 0 or page_index >= len(pdf.pages):
            raise ValueError(f"Page index {page_index} out of range (PDF has {len(pdf.pages)} pages)")

        page = pdf.pages[page_index]
        chars = page.chars
        if not chars:
            return []

        # Group characters into lines by rounding their top coordinate
        lines_map: dict[int, list] = {}
        for ch in chars:
            key = round(ch["top"] / 3)
            lines_map.setdefault(key, []).append(ch)

        lines = []
        for key in sorted(lines_map):
            line_chars = sorted(lines_map[key], key=lambda c: c["x0"])
            text = "".join(c["text"] for c in line_chars)
            if not text.strip():
                continue
            x0 = min(c["x0"] for c in line_chars)
            y0 = min(c["top"] for c in line_chars)
            x1 = max(c["x1"] for c in line_chars)
            y1 = max(c["bottom"] for c in line_chars)
            size = max((c.get("size", 12) for c in line_chars), default=12)
            lines.append({
                "text": text,
                "bbox": (x0, y0, x1, y1),
                "size": float(size),
            })
        return lines


def apply_pdf_edits(input_path: str, output_path: str, edits: list[dict]) -> str:
    """
    Bake staged edits into a new PDF.

    Each edit is a dict with a "kind":
      - "add":     {"page", "x", "y", "text", "size", "color"} — insert text at a point.
      - "replace": {"page", "bbox", "text", "size", "color"} — cover the original
                   bbox with a white rectangle, then write replacement text into it.

    Coordinates are in PDF points (top-left origin).

    Returns:
        output_path.
    """
    replace_edits = [e for e in edits if e.get("kind") == "replace"]
    add_edits = [e for e in edits if e.get("kind") == "add"]

    # Phase 1: draw white rectangles over replaced regions via pikepdf content streams
    with pikepdf.open(input_path) as pdf:
        pages_to_cover = sorted({e["page"] for e in replace_edits})
        for page_index in pages_to_cover:
            n = len(pdf.pages)
            if page_index < 0 or page_index >= n:
                continue
            page = pdf.pages[page_index]
            mb = page.mediabox
            page_h = float(mb[3]) - float(mb[1])

            stream_parts = ["q 1 1 1 rg"]
            for e in replace_edits:
                if e["page"] != page_index:
                    continue
                x0, y0_top, x1, y1_top = e["bbox"]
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

        phase1_buf = io.BytesIO()
        pdf.save(phase1_buf)

    # Phase 2: text overlays via reportlab + pypdf merge
    phase1_buf.seek(0)
    reader = PdfReader(phase1_buf)
    writer = PdfWriter()
    all_text_edits = replace_edits + add_edits

    for page_index, pg in enumerate(reader.pages):
        mb = pg.mediabox
        page_h = float(mb.height)
        page_w = float(mb.width)

        page_edits = [e for e in all_text_edits if e.get("page") == page_index]
        if page_edits:
            buf = io.BytesIO()
            c = rl_canvas.Canvas(buf, pagesize=(page_w, page_h))
            for e in page_edits:
                r, g, b = tuple(e.get("color", (0, 0, 0)))
                c.setFillColorRGB(r, g, b)
                size = e.get("size", 12)
                c.setFont("Helvetica", size)
                if e["kind"] == "add":
                    c.drawString(e["x"], page_h - e["y"], e["text"])
                else:
                    x0, _y0, _x1, y1 = e["bbox"]
                    # Approximate baseline to match original text position
                    baseline_y = y1 - size * 0.2
                    c.drawString(x0, page_h - baseline_y, e["text"])
            c.save()
            buf.seek(0)
            overlay_page = PdfReader(buf).pages[0]
            pg.merge_page(overlay_page)

        writer.add_page(pg)

    with open(output_path, "wb") as f:
        writer.write(f)

    return output_path
