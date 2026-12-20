import hashlib
from pathlib import Path

from app.rag.schemas import KnowledgeDocument

APPROVED_SUFFIXES = {".md", ".txt"}
MAX_DOCUMENT_BYTES = 1_000_000


def discover_documents(root: Path) -> list[KnowledgeDocument]:
    root = root.resolve()
    documents: list[KnowledgeDocument] = []
    for path in sorted(root.rglob("*")):
        if not path.is_file():
            continue
        resolved = path.resolve()
        if root not in resolved.parents:
            raise ValueError("Knowledge document path escaped the configured root")
        if path.suffix.lower() not in APPROVED_SUFFIXES:
            continue
        if path.stat().st_size > MAX_DOCUMENT_BYTES:
            raise ValueError("Knowledge document exceeds size limit")
        content = path.read_text(encoding="utf-8")
        relative = path.relative_to(root).as_posix()
        parts = relative.split("/")
        category = parts[0] if len(parts) > 1 else "uncategorized"
        title = path.stem.replace("-", " ").replace("_", " ").title()
        content_hash = hashlib.sha256(content.encode("utf-8")).hexdigest()
        document_id = hashlib.sha256(relative.encode("utf-8")).hexdigest()[:16]
        documents.append(
            KnowledgeDocument(
                document_id=document_id,
                title=title,
                category=category,
                applicable_role="general",
                source=relative,
                version=content_hash[:12],
                content=content,
                content_hash=content_hash,
            )
        )
    return documents
