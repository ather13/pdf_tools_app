import os
import pikepdf


def web_optimize_pdf(input_path: str, output_path: str) -> tuple[int, int]:
    """
    Optimize a PDF for web viewing using linearization.

    Args:
        input_path: Path to input PDF
        output_path: Path to output PDF

    Returns:
        Tuple of (original_size_bytes, optimized_size_bytes)
    """
    with pikepdf.open(input_path) as pdf:
        pdf.save(
            output_path,
            linearize=True,
            compress_streams=True,
            recompress_flate=True,
            object_stream_mode=pikepdf.ObjectStreamMode.generate,
        )

    original_bytes = os.path.getsize(input_path)
    optimized_bytes = os.path.getsize(output_path)

    return (original_bytes, optimized_bytes)
