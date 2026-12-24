import io
import zipfile
from pathlib import Path

from docx import Document
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas

from app.core.security import hash_password
from app.models.user import User, UserRole
from app.services.resume_import import import_resume_document

PASSWORD = "SyntheticPass123!"
FIXTURES = Path(__file__).resolve().parents[2] / "examples"


def login_headers(client, email: str) -> dict[str, str]:
    response = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": PASSWORD},
    )
    assert response.status_code == 200
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def create_user(db_session, email: str, role: UserRole = UserRole.USER) -> None:
    session, _ = db_session
    session.add(
        User(
            full_name="Synthetic Import User",
            email_normalized=email,
            password_hash=hash_password(PASSWORD),
            role=role,
            is_active=True,
            is_approved=True,
        )
    )
    session.commit()


def pdf_bytes(*, multi_page: bool = False, empty: bool = False) -> bytes:
    output = io.BytesIO()
    pdf = canvas.Canvas(output, pagesize=letter)
    if not empty:
        pdf.drawString(50, 740, "Synthetic Candidate")
        pdf.drawString(50, 720, "synthetic@example.com")
        pdf.drawString(50, 700, "Professional Summary")
        pdf.drawString(50, 680, "Synthetic software engineer.")
        pdf.drawString(50, 660, "Employment")
        pdf.drawString(50, 640, "Software Engineer | Synthetic Company")
        pdf.drawString(50, 620, "January 2020 – Present")
        pdf.drawString(50, 600, "Responsibilities:")
        pdf.drawString(50, 580, "- Built synthetic services.")
        pdf.drawString(50, 560, "Technologies: Python, SQL")
    if multi_page:
        pdf.showPage()
        pdf.drawString(50, 740, "Projects")
        pdf.drawString(50, 720, "Synthetic Project | Python, SQL")
        pdf.drawString(50, 700, "Education")
        pdf.drawString(50, 680, "Synthetic University | Bachelor of Science, 2020")
    pdf.save()
    return output.getvalue()


def docx_bytes() -> bytes:
    output = io.BytesIO()
    document = Document()
    document.add_paragraph("Synthetic Candidate")
    document.add_paragraph("synthetic@example.com")
    document.add_paragraph("Professional Summary")
    document.add_paragraph("Synthetic software engineer.")
    document.add_paragraph("Employment")
    document.add_paragraph("Software Engineer | Synthetic Company")
    document.add_paragraph("January 2020 – Present")
    document.add_paragraph("Responsibilities:")
    document.add_paragraph("- Built synthetic services.")
    document.add_paragraph("Technologies: Python, SQL")
    document.add_paragraph("Education")
    document.add_table(rows=1, cols=2)
    table = document.tables[0]
    table.cell(0, 0).text = "Synthetic University"
    table.cell(0, 1).text = "Bachelor of Science, 2020"
    document.save(output)
    return output.getvalue()


def test_valid_pdf_import_and_no_persistence(client, db_session) -> None:
    create_user(db_session, "pdf-import@example.com")
    headers = login_headers(client, "pdf-import@example.com")
    response = client.post(
        "/api/v1/profiles/import",
        headers=headers,
        files={"file": ("resume.pdf", pdf_bytes(multi_page=True), "application/pdf")},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["source_format"] == "pdf"
    assert body["persisted"] is False
    assert body["review_required"] is True
    assert body["profile"]["contact"]["full_name"] == "Synthetic Candidate"
    assert body["profile"]["employment"][0]["employer"] == "Synthetic Company"
    assert body["profile"]["technical_skills"]["Technical"] == ["Python", "SQL"]


def test_valid_docx_import_includes_table(client, db_session) -> None:
    create_user(db_session, "docx-import@example.com")
    headers = login_headers(client, "docx-import@example.com")
    response = client.post(
        "/api/v1/profiles/import",
        headers=headers,
        files={
            "file": (
                "resume.docx",
                docx_bytes(),
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            )
        },
    )
    assert response.status_code == 200
    body = response.json()
    assert body["source_format"] == "docx"
    assert body["profile"]["employment"][0]["is_current"] is True
    assert body["profile"]["education"][0]["institution"] == "Synthetic University"


def test_unsupported_invalid_and_empty_uploads(client, db_session) -> None:
    create_user(db_session, "validation-import@example.com")
    headers = login_headers(client, "validation-import@example.com")
    unsupported = client.post(
        "/api/v1/profiles/import",
        headers=headers,
        files={"file": ("resume.txt", b"plain text", "text/plain")},
    )
    assert unsupported.status_code == 415
    invalid_pdf = client.post(
        "/api/v1/profiles/import",
        headers=headers,
        files={"file": ("resume.pdf", b"not a pdf", "application/pdf")},
    )
    assert invalid_pdf.status_code == 400
    invalid_docx = client.post(
        "/api/v1/profiles/import",
        headers=headers,
        files={"file": ("resume.docx", b"PKnot-a-real-docx", "application/zip")},
    )
    assert invalid_docx.status_code == 400
    empty = client.post(
        "/api/v1/profiles/import",
        headers=headers,
        files={"file": ("resume.pdf", pdf_bytes(empty=True), "application/pdf")},
    )
    assert empty.status_code == 422


def test_oversized_and_unauthorized_import(client, db_session) -> None:
    response = client.post(
        "/api/v1/profiles/import",
        headers={},
        files={
            "file": (
                "resume.pdf",
                b"%PDF-" + b"x" * (5 * 1024 * 1024),
                "application/pdf",
            )
        },
    )
    assert response.status_code in {401, 413}

    create_user(db_session, "admin-import@example.com", UserRole.ADMIN)
    headers = login_headers(client, "admin-import@example.com")
    blocked = client.post(
        "/api/v1/profiles/import",
        headers=headers,
        files={"file": ("resume.pdf", pdf_bytes(), "application/pdf")},
    )
    assert blocked.status_code == 403


def test_docx_archive_entry_limit_is_enforced() -> None:
    output = io.BytesIO()
    with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("[Content_Types].xml", "<Types/>")
        for index in range(501):
            archive.writestr(f"entry-{index}.txt", "x")
    from app.services.resume_import import ResumeImportError

    try:
        import_resume_document(output.getvalue(), "bomb.docx")
    except ResumeImportError as exc:
        assert exc.status_code == 400
        assert "too many archive entries" in exc.message
    else:
        raise AssertionError("Archive entry limit was not enforced")


def test_pipe_separated_employment_headers_extract_realistic_dates() -> None:
    text = "\n".join(
        [
            "Synthetic Candidate",
            "synthetic@example.com",
            "Employment",
            "TRUIST | Atlanta, GA | Senior AI/ML Engineer | May 2024 – Present",
            "Responsibilities:",
            "- Built synthetic AI services.",
            "Achievements:",
            "- Reduced synthetic latency.",
            "Technologies: Python, SQL",
            "MODERN WOODMEN OF AMERICA | Rock Island, IL | "
            "Senior Machine Learning Engineer | Dec 2022 – Apr 2024",
            "Responsibilities:",
            "- Developed machine learning pipelines.",
        ]
    )
    result = import_resume_document(
        pdf_bytes_from_text(text),
        "realistic.pdf",
    )
    employment = result["profile"]["employment"]
    assert employment[0]["employer"] == "TRUIST"
    assert employment[0]["location"] == "Atlanta, GA"
    assert employment[0]["job_title"] == "Senior AI/ML Engineer"
    assert employment[0]["start_date"] == "2024-05-01"
    assert employment[0]["is_current"] is True
    assert employment[0]["responsibilities"] == ["Built synthetic AI services."]
    assert employment[0]["achievements"] == ["Reduced synthetic latency."]
    assert employment[0]["technologies"] == ["Python", "SQL"]
    assert employment[1]["start_date"] == "2022-12-01"
    assert employment[1]["end_date"] == "2024-04-01"


def pdf_bytes_from_text(text: str) -> bytes:
    output = io.BytesIO()
    pdf = canvas.Canvas(output, pagesize=letter)
    y = 740
    for line in text.splitlines():
        pdf.drawString(50, y, line)
        y -= 20
    pdf.save()
    return output.getvalue()


def test_synthetic_fixtures_exist_and_extract() -> None:
    pdf = (FIXTURES / "synthetic_ai_ml_master_resume.pdf").read_bytes()
    docx = (FIXTURES / "synthetic_ai_ml_master_resume.docx").read_bytes()
    assert pdf.startswith(b"%PDF-")
    assert docx.startswith(b"PK")
    pdf_result = import_resume_document(pdf, "synthetic.pdf")
    docx_result = import_resume_document(docx, "synthetic.docx")
    assert pdf_result["profile"]["contact"]["full_name"] == "Synthetic AI Engineer"
    assert len(pdf_result["profile"]["employment"]) >= 2
    assert len(docx_result["profile"]["employment"]) >= 2
    assert pdf_result["profile"]["employment"][0]["start_date"] == "2024-01-01"
    assert pdf_result["profile"]["employment"][1]["end_date"] == "2023-12-01"
    assert pdf_result["profile"]["professional_summary"]
    assert docx_result["profile"]["education"]
    assert docx_result["profile"]["certifications"]
    assert all(
        "Python" not in str(entry.get("institution", ""))
        for entry in pdf_result["profile"]["education"]
    )
