"""Render immutable drafts as readable PDF documents, without external resources."""
from io import BytesIO
from xml.sax.saxutils import escape
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.pagesizes import A4
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer


def render_pdf(markdown, review_status="PENDING_HUMAN_REVIEW"):
    output = BytesIO()
    styles = getSampleStyleSheet()
    document = SimpleDocTemplate(output, pagesize=A4, rightMargin=48, leftMargin=48,
                                 topMargin=50, bottomMargin=48, title="Synthetic chargeback investigation draft")
    story = [Paragraph("Banking Risk | Investigation draft", styles["Title"]),
             Paragraph(escape(f"Review state: {review_status}"), styles["Normal"]), Spacer(1, 14)]
    for line in markdown.splitlines():
        line = line.strip()
        if not line:
            story.append(Spacer(1, 7))
            continue
        style = styles["Heading2"] if line.startswith("#") else styles["BodyText"]
        text = line.lstrip("# ").replace("**", "")
        story.append(Paragraph(escape(text), style))
    def footer(canvas, doc):
        canvas.setFillColor(colors.HexColor("#52636b")); canvas.setFont("Helvetica", 8)
        canvas.drawString(48, 27, "SYNTHETIC DATA | Human review required | No network submission")
        canvas.drawRightString(A4[0]-48, 27, f"Page {doc.page}")
    document.build(story, onFirstPage=footer, onLaterPages=footer)
    return output.getvalue()
