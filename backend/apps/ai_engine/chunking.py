"""Split extracted document text into passages that keep their position in the source."""

from dataclasses import dataclass

from django.conf import settings
from langchain_text_splitters import Language, RecursiveCharacterTextSplitter

from apps.documents.models import Document


@dataclass(frozen=True)
class Chunk:
    index: int
    content: str
    start: int
    end: int


def _splitter(file_type: str) -> RecursiveCharacterTextSplitter:
    options = {
        "chunk_size": settings.CHUNK_SIZE,
        "chunk_overlap": settings.CHUNK_OVERLAP,
        "add_start_index": True,
    }
    if file_type == Document.FileType.MD:
        # Prefers to break at headings and blank lines, so a requirement stays in one piece.
        return RecursiveCharacterTextSplitter.from_language(Language.MARKDOWN, **options)
    return RecursiveCharacterTextSplitter(separators=["\n\n", "\n", ". ", " ", ""], **options)


def split_document(text: str, file_type: str) -> list[Chunk]:
    chunks: list[Chunk] = []
    for piece in _splitter(file_type).create_documents([text]):
        content = piece.page_content
        if not content.strip():
            continue
        start = int(piece.metadata["start_index"])
        chunks.append(Chunk(index=len(chunks), content=content, start=start, end=start + len(content)))
    return chunks
