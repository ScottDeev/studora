"""Split extracted pages into overlapping, token-limited chunks for embedding."""
import re
import sys
from collections.abc import Callable
from pathlib import Path

from pydantic import BaseModel, Field
from tokenizers import Tokenizer

from app.rag.extraction import Page, extract_pages
from app.core.config import get_settings

settings = get_settings()

EMBEDDING_MODEL = settings.embedding_model
CHUNK_SIZE = 450        # tokens; bge-small reads at most 512, including 2 special tokens
CHUNK_OVERLAP = 75      # tokens of trailing sentences repeated at the start of the next chunk
SENTENCE_END = re.compile(r"(?<=[.!?])\s+")

TokenCounter = Callable[[str], int]


class Sentence(BaseModel):
    """One sentence of a page, with what we need to pack it into chunks."""

    text: str
    page_number: int
    tokens: int
    starts_paragraph: bool


class Chunk(BaseModel):
    """A token-limited piece of a document, ready to embed."""

    text: str
    chunk_index: int = Field(description="Position of the chunk in its document, counting from 0")
    page_start: int
    page_end: int
    token_count: int


def embedding_token_counter() -> TokenCounter:
    """Return a function that counts tokens exactly as the embedding model will, without special tokens."""
    tokenizer = Tokenizer.from_pretrained(EMBEDDING_MODEL)
    return lambda text: len(tokenizer.encode(text, add_special_tokens=False).ids)


def split_sentences(paragraph: str, count_tokens: TokenCounter, limit: int) -> list[str]:
    """Split a paragraph into sentences, cutting any sentence over the limit into runs of words."""
    parts = []
    for sentence in SENTENCE_END.split(paragraph.strip()):
        if not sentence:
            continue
        if count_tokens(sentence) <= limit:
            parts.append(sentence)
            continue
        run = ""
        for word in sentence.split():
            candidate = f"{run} {word}".strip()
            if run and count_tokens(candidate) > limit:
                parts.append(run)
                run = word
            else:
                run = candidate
        parts.append(run)
    return parts


def to_sentences(pages: list[Page], count_tokens: TokenCounter, limit: int) -> list[Sentence]:
    """Break pages into sentences that remember their page and whether they start a paragraph."""
    sentences = []
    for page in pages:
        for paragraph in page.text.split("\n\n"):
            for position, text in enumerate(split_sentences(paragraph, count_tokens, limit)):
                sentences.append(
                    Sentence(
                        text=text,
                        page_number=page.page_number,
                        tokens=count_tokens(text),
                        starts_paragraph=position == 0,
                    )
                )
    return sentences


def join_sentences(sentences: list[Sentence]) -> str:
    """Rebuild text from sentences, with a blank line wherever a new paragraph starts."""
    text = sentences[0].text
    for sentence in sentences[1:]:
        separator = "\n\n" if sentence.starts_paragraph else " "
        text += separator + sentence.text
    return text


def overlap_tail(sentences: list[Sentence], budget: int) -> list[Sentence]:
    """Return the trailing sentences whose tokens fit within the overlap budget."""
    tail = []
    total = 0
    for sentence in reversed(sentences):
        if total + sentence.tokens > budget:
            break
        tail.insert(0, sentence)
        total += sentence.tokens
    return tail


def make_chunk(sentences: list[Sentence], index: int) -> Chunk:
    """Build a Chunk from consecutive sentences."""
    return Chunk(
        text=join_sentences(sentences),
        chunk_index=index,
        page_start=sentences[0].page_number,
        page_end=sentences[-1].page_number,
        token_count=sum(sentence.tokens for sentence in sentences),
    )


def chunk_pages(
    pages: list[Page],
    count_tokens: TokenCounter,
    chunk_size: int = CHUNK_SIZE,
    overlap: int = CHUNK_OVERLAP,
) -> list[Chunk]:
    """Pack sentences greedily into chunks of at most chunk_size tokens, overlapping by about overlap tokens."""
    chunks = []
    current = []
    for sentence in to_sentences(pages, count_tokens, chunk_size):
        if current and sum(s.tokens for s in current) + sentence.tokens > chunk_size:
            chunks.append(make_chunk(current, len(chunks)))
            current = overlap_tail(current, min(overlap, chunk_size - sentence.tokens))
        current.append(sentence)
    if current:
        chunks.append(make_chunk(current, len(chunks)))
    return chunks


if __name__ == "__main__":
    chunks = chunk_pages(extract_pages(Path(sys.argv[1])), embedding_token_counter())
    sizes = [chunk.token_count for chunk in chunks]
    print(f"{len(chunks)} chunks · tokens per chunk: min {min(sizes)}, max {max(sizes)}, average {sum(sizes) / len(sizes):.0f}")
    print(f"\n--- chunk 0 (pages {chunks[0].page_start}-{chunks[0].page_end}) ---\n{chunks[0].text}")
    print(f"\n--- chunk 1 starts with ---\n{chunks[1].text[:300]}")