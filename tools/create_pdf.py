from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer


def create_pdf(
    output_path: str,
    content: str,
    font_size: int = 12,
    margin: float = 72,
    title: str = "",
) -> str:
    """
    Create a PDF from text content with optional title.

    Args:
        output_path: Path to output PDF
        content: Text content (can include multiple paragraphs separated by newlines)
        font_size: Font size in points
        margin: Margin in points (1 inch = 72 points)
        title: Optional title to display at the top

    Returns:
        Path to output PDF
    """
    doc = SimpleDocTemplate(
        output_path,
        pagesize=letter,
        rightMargin=margin,
        leftMargin=margin,
        topMargin=margin,
        bottomMargin=margin,
    )

    styles = getSampleStyleSheet()
    story = []

    # Add title if provided
    if title:
        title_style = ParagraphStyle(
            "CustomTitle",
            parent=styles["Heading1"],
            fontSize=16,
            textColor="black",
            spaceAfter=12,
        )
        story.append(Paragraph(title, title_style))
        story.append(Spacer(1, 0.2 * inch))

    # Add body text - split by paragraphs
    body_style = ParagraphStyle(
        "CustomBody",
        parent=styles["Normal"],
        fontSize=font_size,
        leading=font_size * 1.5,
        spaceAfter=10,
    )

    paragraphs = content.split("\n")
    for para_text in paragraphs:
        if para_text.strip():
            story.append(Paragraph(para_text, body_style))
        else:
            story.append(Spacer(1, 0.1 * inch))

    doc.build(story)

    return output_path
