from app.rag.chunking import chunk_pages
from app.rag.extraction import Page


def count_words(text: str) -> int:
    """A stand-in token counter for tests: one word = one token."""
    return len(text.split())


def numbered_sentences(count: int, start: int = 0) -> str:
    """Return sentences of exactly five words each, e.g. 'Sentence 3 has five words.'"""
    return " ".join(f"Sentence {number} has five words." for number in range(start, start + count))


def test_short_document_becomes_one_chunk():
    pages = [Page(page_number=1, text="One sentence here. Another sentence here.")]

    chunks = chunk_pages(pages, count_words, chunk_size=20, overlap=5)

    assert len(chunks) == 1
    assert chunks[0].text == "One sentence here. Another sentence here."
    assert (chunks[0].page_start, chunks[0].page_end) == (1, 1)


def test_no_chunk_exceeds_chunk_size():
    pages = [Page(page_number=1, text=numbered_sentences(20))]

    chunks = chunk_pages(pages, count_words, chunk_size=20, overlap=5)

    assert len(chunks) > 1
    assert all(count_words(chunk.text) <= 20 for chunk in chunks)


def test_next_chunk_starts_with_the_overlap():
    pages = [Page(page_number=1, text=numbered_sentences(20))]

    chunks = chunk_pages(pages, count_words, chunk_size=20, overlap=5)

    assert chunks[0].text.endswith("Sentence 3 has five words.")
    assert chunks[1].text.startswith("Sentence 3 has five words.")


def test_chunk_indexes_are_sequential():
    pages = [Page(page_number=1, text=numbered_sentences(20))]

    chunks = chunk_pages(pages, count_words, chunk_size=20, overlap=5)

    assert [chunk.chunk_index for chunk in chunks] == list(range(len(chunks)))


def test_chunk_spanning_two_pages_records_both():
    pages = [
        Page(page_number=1, text=numbered_sentences(2)),
        Page(page_number=2, text=numbered_sentences(2, start=2)),
    ]

    chunks = chunk_pages(pages, count_words, chunk_size=50, overlap=5)

    assert len(chunks) == 1
    assert (chunks[0].page_start, chunks[0].page_end) == (1, 2)


def test_paragraph_breaks_are_kept():
    pages = [Page(page_number=1, text="First paragraph here.\n\nSecond paragraph here.")]

    chunks = chunk_pages(pages, count_words, chunk_size=20, overlap=5)

    assert chunks[0].text == "First paragraph here.\n\nSecond paragraph here."


def test_sentence_longer_than_chunk_size_is_split_without_losing_words():
    long_sentence = " ".join(["word"] * 50) + "."
    pages = [Page(page_number=1, text=long_sentence)]

    chunks = chunk_pages(pages, count_words, chunk_size=20, overlap=5)

    assert all(count_words(chunk.text) <= 20 for chunk in chunks)
    assert sum(count_words(chunk.text) for chunk in chunks) == 50


def test_empty_pages_produce_no_chunks():
    pages = [Page(page_number=1, text=""), Page(page_number=2, text="")]

    assert chunk_pages(pages, count_words) == []