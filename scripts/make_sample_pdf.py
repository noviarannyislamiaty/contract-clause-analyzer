"""Render the synthetic marketing contract (data/pdf_source) to a PDF in data/contracts.

Usage: python scripts/make_sample_pdf.py
"""

from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer

ROOT = Path(__file__).resolve().parent.parent


def render(src: Path, dst: Path) -> None:
    styles = getSampleStyleSheet()
    story = []
    for block in src.read_text(encoding="utf-8").split("\n\n"):
        lines = block.strip().split("\n")
        if not lines or not lines[0]:
            continue
        head, rest = lines[0], lines[1:]
        if head.isupper() and not head[0].isdigit():
            story.append(Paragraph(escape(head), styles["Title"]))
        elif head[0].isdigit():
            story.append(Paragraph(escape(head), styles["Heading3"]))
        else:
            rest = lines
        if rest:
            story.append(Paragraph(escape(" ".join(rest)), styles["BodyText"]))
        story.append(Spacer(1, 6))
    SimpleDocTemplate(str(dst), pagesize=A4, title="Synthetic marketing agreement (fictional)").build(story)


if __name__ == "__main__":
    src = ROOT / "data" / "pdf_source" / "E_marigold_kestrel_marketing.txt"
    dst = ROOT / "data" / "contracts" / "E_marigold_kestrel_marketing.pdf"
    render(src, dst)
    print(f"wrote {dst}")
