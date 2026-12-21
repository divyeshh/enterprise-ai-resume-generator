import asyncio
import base64
import json
import sys
import time
from pathlib import Path
from typing import Any

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from app.core.audit import audit_logger
from app.observability.metrics import (
    mcp_export_bytes,
    mcp_export_duration_seconds,
    mcp_exports_total,
)

PROJECT_ROOT = Path(__file__).resolve().parents[3]


class MCPExportError(Exception):
    pass


class MCPClientService:
    def __init__(
        self,
        *,
        timeout_seconds: float = 30.0,
        max_output_bytes: int = 10 * 1024 * 1024,
    ) -> None:
        self.timeout_seconds = timeout_seconds
        self.max_output_bytes = max_output_bytes

    async def discover_tools(self) -> list[str]:
        parameters = StdioServerParameters(
            command=sys.executable,
            args=["-m", "mcp_server.server"],
            cwd=PROJECT_ROOT,
        )
        try:
            async with asyncio.timeout(self.timeout_seconds):
                async with stdio_client(parameters) as (read, write):
                    async with ClientSession(read, write) as session:
                        await session.initialize()
                        result = await session.list_tools()
                        return [tool.name for tool in result.tools]
        except Exception as exc:
            raise MCPExportError("MCP server discovery failed") from exc

    async def export_document(
        self,
        *,
        tool_name: str,
        resume: dict[str, Any],
        template_id: str,
        correlation_id: str,
    ) -> dict[str, Any]:
        if tool_name not in {"generate_resume_pdf", "generate_resume_docx"}:
            raise MCPExportError("Unsupported MCP export tool")
        parameters = StdioServerParameters(
            command=sys.executable,
            args=["-m", "mcp_server.server"],
            cwd=PROJECT_ROOT,
        )
        started = time.monotonic()
        try:
            async with asyncio.timeout(self.timeout_seconds):
                async with stdio_client(parameters) as (read, write):
                    async with ClientSession(read, write) as session:
                        await session.initialize()
                        tools = await session.list_tools()
                        names = {tool.name for tool in tools.tools}
                        if tool_name not in names:
                            raise MCPExportError("MCP export tool unavailable")
                        result = await session.call_tool(
                            tool_name,
                            arguments={
                                "resume": resume,
                                "template_id": template_id,
                            },
                        )
        except MCPExportError:
            raise
        except Exception as exc:
            export_format = "pdf" if tool_name.endswith("pdf") else "docx"
            mcp_exports_total.labels(export_format, "failure").inc()
            raise MCPExportError("MCP tool execution failed") from exc

        payload = getattr(result, "structuredContent", None)
        if not isinstance(payload, dict):
            content = getattr(result, "content", [])
            if content:
                text = getattr(content[0], "text", None)
                if isinstance(text, str):
                    payload = json.loads(text)
        if not isinstance(payload, dict):
            raise MCPExportError("MCP tool returned an invalid response")
        try:
            data = base64.b64decode(payload["base64"], validate=True)
        except (KeyError, ValueError) as exc:
            raise MCPExportError("MCP tool returned invalid document data") from exc
        if len(data) > self.max_output_bytes:
            raise MCPExportError("Generated document exceeds size limit")
        payload["bytes"] = data
        export_format = "pdf" if tool_name.endswith("pdf") else "docx"
        mcp_exports_total.labels(export_format, "success").inc()
        mcp_export_duration_seconds.labels(export_format).observe(
            time.monotonic() - started
        )
        mcp_export_bytes.labels(export_format).observe(len(data))
        audit_logger.info(
            "resume_export_completed",
            correlation_id=correlation_id,
            mcp_tool_name=tool_name,
            template_id=template_id,
            output_size=len(data),
            duration_seconds=round(time.monotonic() - started, 6),
            status="success",
        )
        return payload
