import os
from pdf2image import convert_from_path


def pdf_to_images(
    input_path: str,
    output_dir: str,
    fmt: str = "png",
    dpi: int = 150,
) -> list[str]:
    """
    Convert each page of a PDF to a raster image.

    Requires the Poppler binaries to be installed and available on PATH
    (or set the POPPLER_PATH environment variable).

    Args:
        input_path: Path to the source PDF.
        output_dir: Directory to write image files into.
        fmt: Output format — "png" or "jpeg".
        dpi: Render resolution (dots per inch). Higher values produce
             larger, sharper images. 150 is a reasonable default.

    Returns:
        List of output image file paths, one per page, in page order.
    """
    if fmt not in ("png", "jpeg"):
        raise ValueError("fmt must be 'png' or 'jpeg'.")
    if not os.path.exists(input_path):
        raise FileNotFoundError(f"File not found: {input_path}")

    os.makedirs(output_dir, exist_ok=True)
    extension = "jpg" if fmt == "jpeg" else "png"
    pil_format = "JPEG" if fmt == "jpeg" else "PNG"
    base_name = os.path.splitext(os.path.basename(input_path))[0]

    poppler_path = os.environ.get("POPPLER_PATH")
    pages = convert_from_path(input_path, dpi=dpi, poppler_path=poppler_path)

    output_paths = []
    for i, img in enumerate(pages):
        out_path = os.path.join(output_dir, f"{base_name}_page_{i + 1}.{extension}")
        img.save(out_path, format=pil_format)
        output_paths.append(out_path)

    return output_paths
