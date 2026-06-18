from pypdf import PdfReader, PdfWriter
import os


def split_pdf(input_path: str, output_dir: str, page_ranges: list[tuple] | None = None) -> list[str]:
    """
    Split a PDF into multiple files.

    Args:
        input_path: Path to the source PDF.
        output_dir: Directory to write split files into.
        page_ranges: Optional list of (start, end) 1-based inclusive tuples.
                     If None, each page is saved as its own file.

    Returns:
        List of output file paths.
    """
    if not os.path.exists(input_path):
        raise FileNotFoundError(f"File not found: {input_path}")

    os.makedirs(output_dir, exist_ok=True)
    reader = PdfReader(input_path)
    total_pages = len(reader.pages)
    output_paths = []
    base_name = os.path.splitext(os.path.basename(input_path))[0]

    if page_ranges is None:
        for i, page in enumerate(reader.pages):
            writer = PdfWriter()
            writer.add_page(page)
            out_path = os.path.join(output_dir, f"{base_name}_page_{i + 1}.pdf")
            with open(out_path, "wb") as f:
                writer.write(f)
            output_paths.append(out_path)
    else:
        for idx, (start, end) in enumerate(page_ranges):
            if start < 1 or end > total_pages or start > end:
                raise ValueError(f"Invalid range ({start}, {end}) for a {total_pages}-page PDF.")
            writer = PdfWriter()
            for page_num in range(start - 1, end):
                writer.add_page(reader.pages[page_num])
            out_path = os.path.join(output_dir, f"{base_name}_pages_{start}-{end}.pdf")
            with open(out_path, "wb") as f:
                writer.write(f)
            output_paths.append(out_path)

    return output_paths
