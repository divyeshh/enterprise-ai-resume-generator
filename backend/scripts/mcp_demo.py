import asyncio
import json
from io import BytesIO
from pathlib import Path

from docx import Document
from pypdf import PdfReader

from app.export.mcp_client import MCPClientService


async def main() -> int:
    repo_root = Path(__file__).resolve().parents[2]
    fixture_path = repo_root / "examples" / "synthetic_resume_document.json"
    output_dir = repo_root / "generated_documents"
    output_dir.mkdir(parents=True, exist_ok=True)
    resume = json.loads(fixture_path.read_text(encoding="utf-8"))

    client = MCPClientService(timeout_seconds=30)
    tools = await client.discover_tools()
    if not {
        "generate_resume_pdf",
        "generate_resume_docx",
    }.issubset(tools):
        print("Required MCP tools were not discovered.")
        return 1

    pdf = await client.export_document(
        tool_name="generate_resume_pdf",
        resume=resume,
        template_id="ats_professional",
        correlation_id="mcp-demo",
    )
    docx = await client.export_document(
        tool_name="generate_resume_docx",
        resume=resume,
        template_id="ats_professional",
        correlation_id="mcp-demo",
    )

    pdf_path = output_dir / "synthetic_resume.pdf"
    docx_path = output_dir / "synthetic_resume.docx"
    pdf_path.write_bytes(pdf["bytes"])
    docx_path.write_bytes(docx["bytes"])

    pdf_reader = PdfReader(BytesIO(pdf["bytes"]))
    pdf_text = "\n".join(
        page.extract_text() or "" for page in pdf_reader.pages
    )
    word_document = Document(BytesIO(docx["bytes"]))
    docx_text = "\n".join(
        paragraph.text for paragraph in word_document.paragraphs
    )

    facts_preserved = (
        "Synthetic Candidate" in pdf_text
        and "Synthetic Candidate" in docx_text
        and "Example Software Company" in pdf_text
        and "Example Software Company" in docx_text
    )
    print(
        json.dumps(
            {
                "discovered_tools": sorted(tools),
                "pdf_path": str(pdf_path),
                "pdf_size": len(pdf["bytes"]),
                "pdf_pages": len(pdf_reader.pages),
                "docx_path": str(docx_path),
                "docx_size": len(docx["bytes"]),
                "facts_preserved": facts_preserved,
            },
            indent=2,
        )
    )
    return 0 if facts_preserved else 1


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
