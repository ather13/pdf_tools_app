import io
import os
from pdf2image import convert_from_path


def compare_pdfs_as_images(path_a: str, path_b: str, dpi: int = 100) -> tuple[list[bytes], list[bytes]]:
    """
    Render both PDFs as image sequences for side-by-side comparison.

    Requires the Poppler binaries to be installed and available on PATH
    (or set the POPPLER_PATH environment variable).

    Args:
        path_a: Path to first PDF
        path_b: Path to second PDF
        dpi: Resolution in dots per inch

    Returns:
        Tuple of (list_of_png_bytes_a, list_of_png_bytes_b)
    """
    poppler_path = os.environ.get("POPPLER_PATH")

    def render(path: str) -> list[bytes]:
        pages = convert_from_path(path, dpi=dpi, poppler_path=poppler_path)
        result = []
        for img in pages:
            buf = io.BytesIO()
            img.save(buf, format="PNG")
            result.append(buf.getvalue())
        return result

    return render(path_a), render(path_b)
