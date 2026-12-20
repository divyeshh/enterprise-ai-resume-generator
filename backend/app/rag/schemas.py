from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class KnowledgeDocument:
    document_id: str
    title: str
    category: str
    applicable_role: str
    source: str
    version: str
    content: str
    content_hash: str


@dataclass(frozen=True)
class KnowledgeChunk:
    chunk_id: str
    document_id: str
    text: str
    metadata: dict[str, Any]


@dataclass(frozen=True)
class RetrievalResult:
    chunk_id: str
    document_id: str
    title: str
    text: str
    score: float
    distance: float
    metadata: dict[str, Any] = field(default_factory=dict)
