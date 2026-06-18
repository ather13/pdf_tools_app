from pypdf import PdfReader, PdfWriter


def overlay_pdf(base_path: str, overlay_path: str, output_path: str) -> str:
    """
    Overlay one PDF on top of another.

    Args:
        base_path: Path to base PDF
        overlay_path: Path to PDF to overlay on top
        output_path: Path to output PDF

    Returns:
        Path to output PDF
    """
    base_reader = PdfReader(base_path)
    overlay_reader = PdfReader(overlay_path)

    writer = PdfWriter()
    overlay_pages = overlay_reader.pages

    for i, base_page in enumerate(base_reader.pages):
        # Cycle through overlay pages if overlay has fewer pages than base
        overlay_page = overlay_pages[i % len(overlay_pages)]
        base_page.merge_page(overlay_page)
        writer.add_page(base_page)

    with open(output_path, "wb") as out:
        writer.write(out)

    return output_path
