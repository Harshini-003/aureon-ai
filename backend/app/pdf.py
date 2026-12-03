import io
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer

CRIMSON = colors.HexColor("#850D29")
INK = colors.HexColor("#20070E")
MUTED = colors.HexColor("#65545A")


def executive_pdf(workspace, run, decision):
    stream = io.BytesIO()
    styles = getSampleStyleSheet()
    styles["Title"].textColor = INK
    styles["Title"].alignment = 0
    styles["Heading2"].textColor = CRIMSON
    styles["BodyText"].fontSize = 10
    styles["BodyText"].leading = 15
    styles.add(
        ParagraphStyle("Source", parent=styles["BodyText"], textColor=MUTED, leftIndent=14, borderPadding=4)
    )
    content = []

    def add(value, style="BodyText"):
        content.extend([Paragraph(escape(str(value)), styles[style]), Spacer(1, 7)])

    add(f"{workspace.name}  /  ASSESSMENT {run.id}", "Heading2")
    add("Executive assessment", "Title")
    add("DEMO MODE" if run.provider == "demo" else f"LIVE AI  /  {run.provider.upper()}", "Source")
    add("Analysis objective", "Heading2")
    add(run.prompt)
    add("Executive summary", "Heading2")
    add(run.report["summary"])
    add("Risk findings", "Heading2")
    if not run.report["findings"]:
        add("No source-linked findings were available.")
    sources = {source["id"]: source for source in run.report["evidence"]}
    for number, finding in enumerate(run.report["findings"], 1):
        add(f"{number}. {finding.get('severity', 'unrated').capitalize()} severity", "Heading3")
        add(finding["claim"])
        if mitigation := finding.get("mitigation"):
            add("Recommended mitigation")
            add(mitigation)
        source = sources.get(finding["evidence_id"])
        add(finding["quote"], "Source")
        if source:
            location = (
                f"page {source['page']}"
                if source["name"].lower().endswith(".pdf") and source.get("page")
                else source.get("section") or "document text"
            )
            add(f"{source['name']} / {location} / excerpt {source['id']}", "Source")
    if run.report["limitations"]:
        add("Limitations", "Heading2")
        for limit in run.report["limitations"]:
            add(limit)
    add("Approval record", "Heading2")
    if decision:
        add(f"Approved by {decision['reviewer']} on {decision['created'].replace('T', ' ')}")
        if decision["note"]:
            add(decision["note"])
    else:
        add("Approved. Reviewer metadata unavailable for this record.")

    def decorate(canvas, document):
        width, height = A4
        canvas.setFillColor(CRIMSON)
        canvas.rect(0, height - 9, width, 9, fill=1, stroke=0)
        canvas.setFont("Helvetica-Bold", 9)
        canvas.drawString(50, height - 38, "AUREON AI")
        canvas.setFillColor(MUTED)
        canvas.setFont("Helvetica", 8)
        canvas.drawString(50, 33, "APPROVED EXECUTIVE ASSESSMENT")
        canvas.drawRightString(width - 50, 33, str(document.page))

    document = SimpleDocTemplate(
        stream,
        pagesize=A4,
        title=f"AUREON assessment {run.id}",
        leftMargin=50,
        rightMargin=50,
        topMargin=63,
        bottomMargin=50,
    )
    document.build(content, onFirstPage=decorate, onLaterPages=decorate)
    return stream.getvalue()
