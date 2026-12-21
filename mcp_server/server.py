import sys

from mcp.server.fastmcp import FastMCP

from mcp_server.tools.docx_generator import generate_resume_docx
from mcp_server.tools.pdf_generator import generate_resume_pdf

mcp = FastMCP(
    "ResumeForge Document Export",
    instructions="Generate PDF and DOCX resume documents from validated synthetic resume JSON.",
)


@mcp.tool(
    name="generate_resume_pdf",
    description="Generate an ATS-friendly PDF from validated resume JSON.",
)
def generate_pdf_tool(resume: dict, template_id: str = "ats_professional") -> dict:
    return generate_resume_pdf(resume, template_id)


@mcp.tool(
    name="generate_resume_docx",
    description="Generate an editable DOCX from validated resume JSON.",
)
def generate_docx_tool(resume: dict, template_id: str = "ats_professional") -> dict:
    return generate_resume_docx(resume, template_id)


if __name__ == "__main__":
    try:
        mcp.run(transport="stdio")
    except Exception as exc:
        sys.stderr.write(f"MCP server stopped safely: {exc.__class__.__name__}\n")
        raise
