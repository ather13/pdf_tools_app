from pypdf import PdfReader, PdfWriter
import os


def rotate_pdf(
    input_path: str,
    output_path: str,
    degrees: int = 90,
    pages: list[int] | None = None,
) -> str:
    """
    Rotate pages in a PDF.

    Args:
        input_path: Path to the source PDF.
        output_path: Path for the rotated output PDF.
        degrees: Rotation angle. Must be 90, 180, or 270.
        pages: 1-based list of page numbers to rotate. If None, all pages are rotated.

    Returns:
        output_path on success.
    """
    if degrees not in (90, 180, 270):
        raise ValueError("degrees must be 90, 180, or 270.")
    if not os.path.exists(input_path):
        raise FileNotFoundError(f"File not found: {input_path}")

    reader = PdfReader(input_path)
    writer = PdfWriter()
    total = len(reader.pages)

    rotate_set = set()
    if pages is None:
        rotate_set = set(range(1, total + 1))
    else:
        for p in pages:
            if p < 1 or p > total:
                raise ValueError(f"Page {p} is out of range (1–{total}).")
            rotate_set.add(p)

    for i, page in enumerate(reader.pages):
        if (i + 1) in rotate_set:
            page.rotate(degrees)
        writer.add_page(page)

    with open(output_path, "wb") as f:
        writer.write(f)

    return output_path
