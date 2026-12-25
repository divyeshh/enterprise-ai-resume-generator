import hashlib
import html
import re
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
    text = str(value).strip()
    match = re.match(r"^(\d{4})-(\d{2})(?:-\d{2})?$", text)
    if match:
        months = (
            "Jan", "Feb", "Mar", "Apr", "May", "Jun",
            "Jul", "Aug", "Sep", "Oct", "Nov", "Dec",
        )
        month = int(match.group(2))
        if 1 <= month <= 12:
            return f"{months[month - 1]} {match.group(1)}"
    return text


def generate_pdf(
    resume: dict[str, Any],
    template_id: str = "ats_professional",
) -> tuple[bytes, str]:
    document = validate_resume(resume)
    buffer = BytesIO()
    styles = getSampleStyleSheet()
    title_size = (
        20
        if template_id == "executive_professional"
        else 17
        if template_id == "classic_professional"
        else 18
    )
    body_size = 8.5 if template_id == "compact_professional" else 9
    margin = (
        0.42
        if template_id == "compact_professional"
        else 0.65
        if template_id == "executive_professional"
        else 0.55
    )
    title_style = ParagraphStyle(
        "ResumeTitle",
        parent=styles["Title"],
        alignment=TA_LEFT,
        fontName="Helvetica-Bold",
        fontSize=title_size,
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
        fontSize=body_size,
        leading=12,
        wordWrap="CJK",
    )

    pdf = SimpleDocTemplate(
        buffer,
        pagesize=LETTER,
        rightMargin=margin * inch,
        leftMargin=margin * inch,
        topMargin=0.45 * inch,
        bottomMargin=0.45 * inch,
        title=document.target_role,
    )
    story: list[Any] = []
    contact = document.contact
    name = contact.full_name
    story.append(Paragraph(html.escape(name), title_style))
    contact_parts = [
        contact.email,
        contact.phone or "",
        contact.location or "",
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


def generate_docx(
    resume: dict[str, Any],
    template_id: str = "ats_professional",
) -> tuple[bytes, str]:
    document = validate_resume(resume)
    word = Document()
    section = word.sections[0]
    margin = (
        28
        if template_id == "compact_professional"
        else 44
        if template_id == "executive_professional"
        else 36
    )
    section.top_margin = Pt(margin)
    section.bottom_margin = Pt(margin)
    section.left_margin = Pt(margin)
    section.right_margin = Pt(margin)

    contact = document.contact
    title = word.add_paragraph()
    title.alignment = WD_ALIGN_PARAGRAPH.LEFT
    title.add_run(contact.full_name).bold = True
    title.style = "Title"
    contact_parts = [
        contact.email,
        contact.phone or "",
        contact.location or "",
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
