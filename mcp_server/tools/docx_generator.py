import base64

from mcp_server.tools.renderer import generate_docx


def generate_resume_docx(resume: dict, template_id: str = "ats_professional") -> dict:
    if template_id not in {
        "ats_professional",
        "classic_professional",
        "modern_technical",
        "compact_professional",
        "executive_professional",
    }:
        raise ValueError("Unsupported template")
    data, checksum = generate_docx(resume, template_id)
    return {
        "format": "docx",
        "template_id": template_id,
        "content_type": (
            "application/vnd.openxmlformats-officedocument."
            "wordprocessingml.document"
        ),
        "base64": base64.b64encode(data).decode("ascii"),
        "output_size": len(data),
        "checksum": checksum,
    }
