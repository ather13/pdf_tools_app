import html as _html
import pdfplumber
from pdf2docx import Converter


def pdf_to_docx(input_path: str, output_path: str) -> str:
    """
    Convert PDF to Word document (.docx).

    Args:
        input_path: Path to input PDF
        output_path: Path to output DOCX file

    Returns:
        Path to output DOCX file
    """
    cv = Converter(input_path)
    cv.convert(output_path)
    cv.close()

    return output_path


def pdf_to_txt(input_path: str, output_path: str) -> str:
    """
    Convert PDF to plain text.

    Args:
        input_path: Path to input PDF
        output_path: Path to output TXT file

    Returns:
        Path to output TXT file
    """
    text = ""
    with pdfplumber.open(input_path) as pdf:
        for page in pdf.pages:
            text += (page.extract_text() or "") + "\n" + "=" * 80 + "\n"

    with open(output_path, "w", encoding="utf-8") as f:
        f.write(text)

    return output_path


def pdf_to_html(input_path: str, output_path: str) -> str:
    """
    Convert PDF to HTML.

    Args:
        input_path: Path to input PDF
        output_path: Path to output HTML file

    Returns:
        Path to output HTML file
    """
    html_parts = ["<html><body>\n"]

    with pdfplumber.open(input_path) as pdf:
        for page in pdf.pages:
            chars = page.chars
            if chars:
                # Group characters into lines by rounding their top coordinate
                lines_map: dict[int, list] = {}
                for ch in chars:
                    key = round(ch["top"] / 3)
                    lines_map.setdefault(key, []).append(ch)

                html_parts.append("<div>\n")
                for key in sorted(lines_map):
                    line_chars = sorted(lines_map[key], key=lambda c: c["x0"])
                    line_text = "".join(c["text"] for c in line_chars)
                    html_parts.append(f"  <p>{_html.escape(line_text)}</p>\n")
                html_parts.append("</div>\n")

            html_parts.append("<hr />\n")

    html_parts.append("</body></html>")

    with open(output_path, "w", encoding="utf-8") as f:
        f.write("".join(html_parts))

    return output_path
