import os
import platform


def webpage_to_pdf(url: str, output_path: str) -> str:
    """
    Convert a webpage to PDF.

    Args:
        url: URL to convert
        output_path: Path to output PDF

    Returns:
        Path to output PDF
    """
    try:
        import pdfkit
    except ImportError:
        raise RuntimeError(
            "pdfkit is not installed. Run: pip install pdfkit\n"
            "Also install wkhtmltopdf from: https://wkhtmltopdf.org/downloads.html"
        )

    # Try to auto-detect Windows default installation path
    config = None
    if platform.system() == "Windows":
        default_path = r"C:\Program Files\wkhtmltopdf\bin\wkhtmltopdf.exe"
        if os.path.exists(default_path):
            config = pdfkit.configuration(wkhtmltopdf=default_path)

    try:
        if config:
            pdfkit.from_url(url, output_path, configuration=config)
        else:
            pdfkit.from_url(url, output_path)
    except Exception as e:
        if "wkhtmltopdf" in str(e).lower():
            raise RuntimeError(
                "wkhtmltopdf binary not found. Install it from: "
                "https://wkhtmltopdf.org/downloads.html\n"
                "Then restart the application or add it to your PATH."
            )
        raise

    return output_path
