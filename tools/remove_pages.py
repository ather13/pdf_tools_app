from pypdf import PdfReader, PdfWriter


def remove_pdf_pages(input_path: str, output_path: str, pages_to_remove: list[int]) -> str:
    """
    Remove specified pages from a PDF.

    Args:
        input_path: Path to input PDF
        output_path: Path to output PDF
        pages_to_remove: List of 1-based page numbers to remove

    Returns:
        Path to output PDF
    """
    reader = PdfReader(input_path)
    total_pages = len(reader.pages)

    # Convert to 0-based set
    remove_set = {p - 1 for p in pages_to_remove}

    # Validate
    for p in remove_set:
        if p < 0 or p >= total_pages:
            raise ValueError(f"Page {p + 1} is out of range (PDF has {total_pages} pages)")

    # Check result won't be empty
    if len(remove_set) >= total_pages:
        raise ValueError("Cannot remove all pages from the PDF")

    writer = PdfWriter()
    for i, page in enumerate(reader.pages):
        if i not in remove_set:
            writer.add_page(page)

    with open(output_path, "wb") as out:
        writer.write(out)

    return output_path
