from pypdf import PdfReader, PdfWriter


def rearrange_pdf_pages(input_path: str, output_path: str, new_order: list[int]) -> str:
    """
    Rearrange pages in a PDF by specifying a new page order.

    Args:
        input_path: Path to input PDF
        output_path: Path to output PDF
        new_order: List of 1-based page numbers in desired order (e.g., [3, 1, 2])

    Returns:
        Path to output PDF
    """
    reader = PdfReader(input_path)
    total_pages = len(reader.pages)

    # Validate all indices
    for p in new_order:
        if p < 1 or p > total_pages:
            raise ValueError(f"Page {p} is out of range (PDF has {total_pages} pages)")

    writer = PdfWriter()
    for page_num in new_order:
        writer.add_page(reader.pages[page_num - 1])

    with open(output_path, "wb") as out:
        writer.write(out)

    return output_path
