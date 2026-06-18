from pypdf import PdfReader, PdfWriter


def extract_pdf_pages(input_path: str, output_path: str, pages_to_keep: list[int]) -> str:
    """
    Extract specified pages from a PDF into a new PDF.

    Args:
        input_path: Path to input PDF
        output_path: Path to output PDF
        pages_to_keep: List of 1-based page numbers to keep

    Returns:
        Path to output PDF
    """
    reader = PdfReader(input_path)
    total_pages = len(reader.pages)

    # Convert to 0-based set for validation
    keep_set = set()
    for p in pages_to_keep:
        if p < 1 or p > total_pages:
            raise ValueError(f"Page {p} is out of range (PDF has {total_pages} pages)")
        keep_set.add(p - 1)

    if not keep_set:
        raise ValueError("No pages specified to keep")

    writer = PdfWriter()
    for i in sorted(keep_set):
        writer.add_page(reader.pages[i])

    with open(output_path, "wb") as out:
        writer.write(out)

    return output_path
