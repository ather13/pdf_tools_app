from pypdf import PdfWriter, PdfReader
import os


def merge_pdfs(input_paths: list[str], output_path: str) -> str:
    """
    Merge multiple PDFs into one.

    Args:
        input_paths: List of paths to PDFs to merge (in order).
        output_path: Path for the merged output PDF.

    Returns:
        output_path on success.
    """
    if not input_paths:
        raise ValueError("No input files provided.")

    writer = PdfWriter()

    for path in input_paths:
        if not os.path.exists(path):
            raise FileNotFoundError(f"File not found: {path}")
        reader = PdfReader(path)
        for page in reader.pages:
            writer.add_page(page)

    with open(output_path, "wb") as f:
        writer.write(f)

    return output_path
