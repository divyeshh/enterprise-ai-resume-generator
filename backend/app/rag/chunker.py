import hashlib

from app.rag.schemas import KnowledgeChunk, KnowledgeDocument


def split_words(text: str, size_words: int) -> list[str]:
    words = text.split()
    chunks: list[str] = []
    for start in range(0, len(words), size_words):
        chunk = " ".join(words[start : start + size_words]).strip()
        if chunk:
            chunks.append(chunk)
    return chunks


def chunk_document(
    document: KnowledgeDocument,
    *,
    chunk_size_words: int = 220,
    overlap_words: int = 30,
) -> list[KnowledgeChunk]:
    if overlap_words >= chunk_size_words:
        raise ValueError("Chunk overlap must be smaller than chunk size")
    chunks: list[KnowledgeChunk] = []
    sections = document.content.split("\n#")
    position = 0
    for section_index, section in enumerate(sections):
        section = section.strip()
        if not section:
            continue
        if section_index > 0:
            section = "#" + section
        paragraphs = [
            paragraph.strip()
            for paragraph in section.split("\n\n")
            if paragraph.strip()
        ]
        for paragraph in paragraphs:
            words = paragraph.split()
            start = 0
            while start < len(words):
                selected = words[start : start + chunk_size_words]
                text = " ".join(selected).strip()
                if text:
                    chunk_id = hashlib.sha256(
                        f"{document.document_id}:{position}:{text}".encode("utf-8")
                    ).hexdigest()[:16]
                    chunks.append(
                        KnowledgeChunk(
                            chunk_id=chunk_id,
                            document_id=document.document_id,
                            text=text,
                            metadata={
                                "document_id": document.document_id,
                                "document_title": document.title,
                                "category": document.category,
                                "applicable_role": document.applicable_role,
                                "source": document.source,
                                "document_version": document.version,
                                "chunk_position": position,
                            },
                        )
                    )
                    position += 1
                if len(selected) < chunk_size_words:
                    break
                start += max(1, chunk_size_words - overlap_words)
    return chunks
