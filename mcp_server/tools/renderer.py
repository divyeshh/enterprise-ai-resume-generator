import hashlib
import html
from io import BytesIO
from typing import Any

from app.schemas.resume import ResumeDocument
from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Pt
from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import LETTER
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import (
    Paragraph,
    SimpleDocTemplate,
)

MAX_DOCUMENT_BYTES = 10 * 1024 * 1024


def validate_resume(resume: dict[str, Any]) -> ResumeDocument:
    return ResumeDocument.model_validate(resume)


def format_date(value: Any) -> str:
    if value is None:
        return ""
    return str(value)


def generate_pdf(resume: dict[str, Any]) -> tuple[bytes, str]:
    document = validate_resume(resume)
    buffer = BytesIO()
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "ResumeTitle",
        parent=styles["Title"],
        alignment=TA_LEFT,
        fontName="Helvetica-Bold",
        fontSize=18,
        leading=21,
        spaceAfter=8,
    )
    heading_style = ParagraphStyle(
        "ResumeHeading",
        parent=styles["Heading2"],
        fontName="Helvetica-Bold",
        fontSize=11,
        textColor=colors.HexColor("#1f2937"),
        leading=14,
        spaceBefore=8,
        spaceAfter=4,
    )
    body_style = ParagraphStyle(
        "ResumeBody",
        parent=styles["BodyText"],
        fontName="Helvetica",
        fontSize=9,
        leading=12,
        wordWrap="CJK",
    )

    pdf = SimpleDocTemplate(
        buffer,
        pagesize=LETTER,
        rightMargin=0.55 * inch,
        leftMargin=0.55 * inch,
        topMargin=0.45 * inch,
        bottomMargin=0.45 * inch,
        title=document.target_role,
    )
    story: list[Any] = []
    contact = document.contact
    name = str(contact.get("full_name") or "")
    story.append(Paragraph(html.escape(name), title_style))
    contact_parts = [
        str(contact.get("email") or ""),
        str(contact.get("phone") or ""),
        str(contact.get("location") or ""),
    ]
    story.append(
        Paragraph(
            html.escape(" | ".join(part for part in contact_parts if part)),
            body_style,
        )
    )

    if document.professional_summary:
        story.append(Paragraph("Professional Summary", heading_style))
        story.append(
            Paragraph(html.escape(document.professional_summary), body_style)
        )

    if document.technical_skills:
        story.append(Paragraph("Technical Skills", heading_style))
        for category in document.technical_skills:
            story.append(
                Paragraph(
                    f"<b>{html.escape(category.category)}:</b> "
                    + ", ".join(html.escape(skill) for skill in category.skills),
                    body_style,
                )
            )

    if document.employment:
        story.append(Paragraph("Professional Experience", heading_style))
        for item in document.employment:
            end = "Present" if item.is_current else format_date(item.end_date)
            story.append(
                Paragraph(
                    f"<b>{html.escape(item.job_title)}</b> "
                    f"— {html.escape(item.employer)}",
                    body_style,
                )
            )
            story.append(
                Paragraph(
                    f"{format_date(item.start_date)} – {end}",
                    body_style,
                )
            )
            for achievement in item.achievements:
                story.append(Paragraph(f"• {html.escape(achievement)}", body_style))
            for responsibility in item.responsibilities:
                story.append(
                    Paragraph(f"• {html.escape(responsibility)}", body_style)
                )

    if document.projects:
        story.append(Paragraph("Projects", heading_style))
        for item in document.projects:
            story.append(
                Paragraph(f"<b>{html.escape(item.name)}</b>", body_style)
            )
            story.append(Paragraph(html.escape(item.description), body_style))
            for result in item.results:
                story.append(Paragraph(f"• {html.escape(result)}", body_style))

    if document.education:
        story.append(Paragraph("Education", heading_style))
        for item in document.education:
            story.append(
                Paragraph(
                    f"<b>{html.escape(item.institution)}</b>"
                    + (
                        f" — {html.escape(item.degree)}"
                        if item.degree
                        else ""
                    ),
                    body_style,
                )
            )

    if document.certifications:
        story.append(Paragraph("Certifications", heading_style))
        for item in document.certifications:
            story.append(
                Paragraph(
                    f"{html.escape(item.name)} — {html.escape(item.issuer)}",
                    body_style,
                )
            )

    if document.achievements:
        story.append(Paragraph("Achievements", heading_style))
        for achievement in document.achievements:
            story.append(Paragraph(f"• {html.escape(achievement)}", body_style))

    pdf.build(story)
    data = buffer.getvalue()
    if len(data) > MAX_DOCUMENT_BYTES:
        raise ValueError("Generated PDF exceeds size limit")
    checksum = hashlib.sha256(data).hexdigest()
    return data, checksum


def generate_docx(resume: dict[str, Any]) -> tuple[bytes, str]:
    document = validate_resume(resume)
    word = Document()
    section = word.sections[0]
    section.top_margin = Pt(36)
    section.bottom_margin = Pt(36)
    section.left_margin = Pt(36)
    section.right_margin = Pt(36)

    contact = document.contact
    title = word.add_paragraph()
    title.alignment = WD_ALIGN_PARAGRAPH.LEFT
    title.add_run(str(contact.get("full_name") or "")).bold = True
    title.style = "Title"
    contact_parts = [
        str(contact.get("email") or ""),
        str(contact.get("phone") or ""),
        str(contact.get("location") or ""),
    ]
    word.add_paragraph(" | ".join(part for part in contact_parts if part))

    def heading(text: str) -> None:
        word.add_heading(text, level=1)

    def bullet(text: str) -> None:
        word.add_paragraph(text, style="List Bullet")

    if document.professional_summary:
        heading("Professional Summary")
        word.add_paragraph(document.professional_summary)

    if document.technical_skills:
        heading("Technical Skills")
        for category in document.technical_skills:
            word.add_paragraph(
                f"{category.category}: " + ", ".join(category.skills)
            )

    if document.employment:
        heading("Professional Experience")
        for item in document.employment:
            end = "Present" if item.is_current else format_date(item.end_date)
            paragraph = word.add_paragraph()
            run = paragraph.add_run(f"{item.job_title} — {item.employer}")
            run.bold = True
            word.add_paragraph(
                f"{format_date(item.start_date)} – {end}"
            )
            for achievement in item.achievements:
                bullet(achievement)
            for responsibility in item.responsibilities:
                bullet(responsibility)

    if document.projects:
        heading("Projects")
        for item in document.projects:
            paragraph = word.add_paragraph()
            run = paragraph.add_run(item.name)
            run.bold = True
            word.add_paragraph(item.description)
            for result in item.results:
                bullet(result)

    if document.education:
        heading("Education")
        for item in document.education:
            text = item.institution
            if item.degree:
                text += f" — {item.degree}"
            word.add_paragraph(text)

    if document.certifications:
        heading("Certifications")
        for item in document.certifications:
            word.add_paragraph(f"{item.name} — {item.issuer}")

    if document.achievements:
        heading("Achievements")
        for achievement in document.achievements:
            bullet(achievement)

    buffer = BytesIO()
    word.save(buffer)
    data = buffer.getvalue()
    if len(data) > MAX_DOCUMENT_BYTES:
        raise ValueError("Generated DOCX exceeds size limit")
    checksum = hashlib.sha256(data).hexdigest()
    return data, checksum
