import json
from pathlib import Path

import pytest
from docx import Document
from mcp_server.tools.docx_generator import generate_resume_docx
from mcp_server.tools.pdf_generator import generate_resume_pdf
from pypdf import PdfReader

from app.core.security import hash_password
from app.export.mcp_client import MCPClientService
from app.models.domain import (
    CandidateProfile,
    JobDescription,
    Resume,
    ResumeGenerationStatus,
)
from app.models.user import User, UserRole

PASSWORD = "SyntheticPass123!"


def create_export_user(db_session, email: str) -> tuple[object, dict[str, str], object]:
    session, _ = db_session
    user = User(
        full_name="Synthetic Export User",
        email_normalized=email,
        password_hash=hash_password(PASSWORD),
        role=UserRole.USER,
        is_active=True,
        is_approved=True,
    )
    session.add(user)
    session.commit()
    return user, {}, session


def login_headers(client, email: str) -> dict[str, str]:
    response = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": PASSWORD},
    )
    assert response.status_code == 200
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


FIXTURE = (
    Path(__file__).resolve().parents[2] / "examples" / "synthetic_resume_document.json"
)


def load_resume() -> dict:
    return json.loads(FIXTURE.read_text(encoding="utf-8"))


def test_pdf_generation_text_and_metadata() -> None:
    artifact = generate_resume_pdf(load_resume())
    assert artifact["format"] == "pdf"
    assert artifact["output_size"] > 100
    assert artifact["checksum"]
    import base64
    from io import BytesIO

    data = base64.b64decode(artifact["base64"])
    reader = PdfReader(BytesIO(data))
    text = "\n".join(page.extract_text() or "" for page in reader.pages)
    assert "Synthetic Candidate" in text
    assert "Professional Experience" in text
    assert "Example Software Company" in text


def test_pdf_user_markup_is_not_rendered_as_html() -> None:
    resume = load_resume()
    resume["professional_summary"] = (
        '<img src="http://127.0.0.1:9/synthetic-private-request">'
    )
    artifact = generate_resume_pdf(resume)
    import base64
    from io import BytesIO

    data = base64.b64decode(artifact["base64"])
    reader = PdfReader(BytesIO(data))
    text = "\n".join(page.extract_text() or "" for page in reader.pages)
    assert "<img src=" in text


def test_template_variants_generate_supported_documents() -> None:
    for template_id in (
        "ats_professional",
        "classic_professional",
        "modern_technical",
        "compact_professional",
    ):
        pdf = generate_resume_pdf(load_resume(), template_id)
        docx = generate_resume_docx(load_resume(), template_id)
        assert pdf["template_id"] == template_id
        assert docx["template_id"] == template_id
        assert pdf["output_size"] > 100
        assert docx["output_size"] > 100


def test_docx_generation_reopen() -> None:
    artifact = generate_resume_docx(load_resume())
    assert artifact["format"] == "docx"
    import base64
    from io import BytesIO

    data = base64.b64decode(artifact["base64"])
    document = Document(BytesIO(data))
    text = "\n".join(paragraph.text for paragraph in document.paragraphs)
    assert "Synthetic Candidate" in text
    assert "Professional Experience" in text
    assert "Example Software Company" in text


@pytest.mark.anyio
async def test_mcp_discovery_and_real_stdio_tools() -> None:
    client = MCPClientService(timeout_seconds=30)
    tools = await client.discover_tools()
    assert "generate_resume_pdf" in tools
    assert "generate_resume_docx" in tools

    pdf = await client.export_document(
        tool_name="generate_resume_pdf",
        resume=load_resume(),
        template_id="ats_professional",
        correlation_id="synthetic-test",
    )
    docx = await client.export_document(
        tool_name="generate_resume_docx",
        resume=load_resume(),
        template_id="ats_professional",
        correlation_id="synthetic-test",
    )
    assert pdf["format"] == "pdf"
    assert docx["format"] == "docx"
    assert len(pdf["bytes"]) > 100
    assert len(docx["bytes"]) > 100


def test_export_authentication(client) -> None:
    response = client.get(
        "/api/v1/resumes/00000000-0000-0000-0000-000000000000/export/pdf"
    )
    assert response.status_code == 401


def test_export_ownership_and_status(client, db_session) -> None:
    session, _ = db_session
    owner = User(
        full_name="Synthetic Owner",
        email_normalized="owner-export@example.com",
        password_hash=hash_password(PASSWORD),
        role=UserRole.USER,
        is_active=True,
        is_approved=True,
    )
    other = User(
        full_name="Synthetic Other",
        email_normalized="other-export@example.com",
        password_hash=hash_password(PASSWORD),
        role=UserRole.USER,
        is_active=True,
        is_approved=True,
    )
    session.add_all([owner, other])
    session.commit()

    profile = CandidateProfile(
        user_id=owner.id,
        title="Synthetic Profile",
        profile_json=load_resume(),
    )
    job = JobDescription(
        user_id=owner.id,
        title="Synthetic Job",
        raw_description="Synthetic job description.",
    )
    session.add_all([profile, job])
    session.commit()
    resume = Resume(
        user_id=owner.id,
        candidate_profile_id=profile.id,
        job_description_id=job.id,
        title="Synthetic Resume",
        generation_status=ResumeGenerationStatus.COMPLETED,
        resume_json=load_resume(),
        review_results={"approved": True, "quality_assessment": "good"},
        profile_snapshot=load_resume(),
        job_snapshot={
            "title": "Synthetic Job",
            "raw_description": "Synthetic job description.",
        },
    )
    session.add(resume)
    session.commit()

    owner_headers = login_headers(client, "owner-export@example.com")
    other_headers = login_headers(client, "other-export@example.com")
    assert (
        client.get(
            f"/api/v1/resumes/{resume.id}/export/pdf",
            headers=other_headers,
        ).status_code
        == 404
    )

    pending = client.get(
        f"/api/v1/resumes/{resume.id}/export/pdf",
        headers=owner_headers,
    )
    assert pending.status_code == 200
    assert pending.headers["content-type"].startswith("application/pdf")
    assert pending.headers["cache-control"] == "no-store"

    resume.review_results = {"approved": True, "quality_assessment": "needs_revision"}
    session.commit()
    detail = client.get(f"/api/v1/resumes/{resume.id}", headers=owner_headers)
    assert detail.json()["generation_status"] == "needs_review"
    assert (
        client.get(
            f"/api/v1/resumes/{resume.id}/export/pdf",
            headers=owner_headers,
        ).status_code
        == 409
    )
    assert (
        client.get(
            f"/api/v1/resumes/{resume.id}/export/pdf",
            headers=owner_headers,
            params={"acknowledge_review": "true"},
        ).status_code
        == 200
    )
    resume.review_results = {
        "approved": True,
        "quality_assessment": "good",
        "factual_issues": [
            {
                "severity": "blocking",
                "code": "unsupported_certification",
                "message": "Unsupported certification.",
            }
        ],
    }
    session.commit()
    blocked = client.get(
        f"/api/v1/resumes/{resume.id}/export/pdf",
        headers=owner_headers,
        params={"acknowledge_review": "true"},
    )
    assert blocked.status_code == 409
    assert "blocking factual issues" in blocked.json()["detail"]


def test_manual_resume_edit_creates_version_and_requires_review(
    client,
    db_session,
) -> None:
    session, _ = db_session
    owner = User(
        full_name="Synthetic Version User",
        email_normalized="version-export@example.com",
        password_hash=hash_password(PASSWORD),
        role=UserRole.USER,
        is_active=True,
        is_approved=True,
    )
    session.add(owner)
    session.commit()
    profile = CandidateProfile(
        user_id=owner.id,
        title="Synthetic Profile",
        profile_json=load_resume(),
    )
    job = JobDescription(
        user_id=owner.id,
        title="Synthetic Job",
        raw_description="Synthetic job description.",
    )
    session.add_all([profile, job])
    session.commit()
    resume = Resume(
        user_id=owner.id,
        candidate_profile_id=profile.id,
        job_description_id=job.id,
        title="Editable Resume",
        generation_status=ResumeGenerationStatus.COMPLETED,
        resume_json=load_resume(),
        review_results={"approved": True, "quality_assessment": "good"},
        profile_snapshot=load_resume(),
        job_snapshot={
            "title": "Synthetic Job",
            "raw_description": "Synthetic job description.",
        },
    )
    session.add(resume)
    session.commit()
    headers = login_headers(client, "version-export@example.com")
    edited = load_resume()
    edited["professional_summary"] = "Manually reviewed synthetic summary."
    response = client.patch(
        f"/api/v1/resumes/{resume.id}/content",
        headers=headers,
        params={"template_id": "modern_technical"},
        json=edited,
    )
    assert response.status_code == 200
    assert response.json()["generation_status"] == "needs_review"
    assert response.json()["template_id"] == "modern_technical"

    versions = client.get(
        f"/api/v1/resumes/{resume.id}/versions",
        headers=headers,
    )
    assert versions.status_code == 200
    assert len(versions.json()) == 1
    version_id = versions.json()[0]["id"]
    restored = client.post(
        f"/api/v1/resumes/{resume.id}/versions/{version_id}/restore",
        headers=headers,
    )
    assert restored.status_code == 200
    assert restored.json()["template_id"] == "modern_technical"


def test_needs_review_requires_acknowledgment(client, db_session) -> None:
    session, _ = db_session
    owner = User(
        full_name="Synthetic Review User",
        email_normalized="review-export@example.com",
        password_hash=hash_password(PASSWORD),
        role=UserRole.USER,
        is_active=True,
        is_approved=True,
    )
    session.add(owner)
    session.commit()
    profile = CandidateProfile(
        user_id=owner.id,
        title="Synthetic Profile",
        profile_json=load_resume(),
    )
    job = JobDescription(
        user_id=owner.id,
        title="Synthetic Job",
        raw_description="Synthetic job description.",
    )
    session.add_all([profile, job])
    session.commit()
    resume = Resume(
        user_id=owner.id,
        candidate_profile_id=profile.id,
        job_description_id=job.id,
        title="Needs Review Resume",
        generation_status=ResumeGenerationStatus.NEEDS_REVIEW,
        resume_json=load_resume(),
        review_results={"approved": False, "quality_assessment": "needs_revision"},
        profile_snapshot=load_resume(),
        job_snapshot={
            "title": "Synthetic Job",
            "raw_description": "Synthetic job description.",
        },
    )
    session.add(resume)
    session.commit()

    headers = login_headers(client, "review-export@example.com")
    rejected = client.get(
        f"/api/v1/resumes/{resume.id}/export/docx",
        headers=headers,
    )
    assert rejected.status_code == 409

    accepted = client.get(
        f"/api/v1/resumes/{resume.id}/export/docx",
        headers=headers,
        params={"acknowledge_review": "true"},
    )
    assert accepted.status_code == 200

    resume.review_results = {
        "approved": False,
        "quality_assessment": "needs_revision",
        "factual_issues": [
            {
                "severity": "blocking",
                "code": "unsupported_certification",
                "message": "Remove the unsupported certification.",
            }
        ],
    }
    session.commit()
    blocked = client.get(
        f"/api/v1/resumes/{resume.id}/export/docx",
        headers=headers,
        params={"acknowledge_review": "true"},
    )
    assert blocked.status_code == 409
    assert "blocking factual issues" in blocked.json()["detail"]
