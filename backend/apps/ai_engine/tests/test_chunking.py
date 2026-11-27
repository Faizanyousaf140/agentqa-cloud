import pytest

from apps.ai_engine.chunking import split_document

LONG_TEXT = "\n\n".join(f"Paragraph {i}. " + ("The system shall validate input. " * 6) for i in range(30))


def test_short_text_is_one_chunk_with_exact_offsets():
    text = "REQ-1: The user can log in."
    [chunk] = split_document(text, "txt")
    assert (chunk.index, chunk.start, chunk.end, chunk.content) == (0, 0, len(text), text)


def test_long_text_is_split_and_every_chunk_points_back_to_its_source(settings):
    settings.CHUNK_SIZE, settings.CHUNK_OVERLAP = 400, 60
    chunks = split_document(LONG_TEXT, "txt")
    assert len(chunks) > 5
    assert [c.index for c in chunks] == list(range(len(chunks)))
    for chunk in chunks:
        assert len(chunk.content) <= 400
        assert LONG_TEXT[chunk.start : chunk.end] == chunk.content  # offsets are exact


def test_chunks_cover_the_whole_document(settings):
    settings.CHUNK_SIZE, settings.CHUNK_OVERLAP = 400, 60
    chunks = split_document(LONG_TEXT, "txt")
    covered = set()
    for c in chunks:
        covered.update(range(c.start, c.end))
    uncovered = [i for i, ch in enumerate(LONG_TEXT) if not ch.isspace() and i not in covered]
    assert uncovered == []  # no text is silently dropped


def test_neighbouring_chunks_overlap(settings):
    settings.CHUNK_SIZE, settings.CHUNK_OVERLAP = 400, 80
    chunks = split_document("word " * 500, "txt")
    assert all(a.end > b.start for a, b in zip(chunks, chunks[1:], strict=False))


def test_markdown_prefers_breaking_at_headings(settings):
    settings.CHUNK_SIZE, settings.CHUNK_OVERLAP = 120, 0
    text = "# Login\n" + "Users log in with email. " * 3 + "\n\n# Payment\n" + "Cards are charged once. " * 3
    chunks = split_document(text, "md")
    assert any(c.content.startswith("# Payment") for c in chunks)


@pytest.mark.parametrize("text", ["", "   \n\n  "])
def test_blank_text_produces_no_chunks(text):
    assert split_document(text, "txt") == []
