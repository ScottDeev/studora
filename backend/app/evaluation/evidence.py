"""Match evidence snippets against text, and check a dataset's evidence against a document."""
import re
import unicodedata

from app.evaluation.dataset import EvalQuestion
from app.rag.chunking import Chunk
from app.rag.extraction import Page

WHITESPACE = re.compile(r"\s+")
QUOTES = str.maketrans({"\u2018": "'", "\u2019": "'", "\u201c": '"', "\u201d": '"'})


def normalize(text: str) -> str:
    """Fold Unicode forms, curly quotes, whitespace and case so formatting differences don't block a match."""
    text = unicodedata.normalize("NFKC", text).translate(QUOTES)
    return WHITESPACE.sub(" ", text).strip().casefold()


def matched_snippets(text: str, evidence: list[str]) -> set[int]:
    """Return the positions of the evidence snippets that appear in text."""
    haystack = normalize(text)
    return {index for index, snippet in enumerate(evidence) if normalize(snippet) in haystack}


def check_evidence(questions: list[EvalQuestion], pages: list[Page], chunks: list[Chunk]) -> list[str]:
    """List every snippet that is missing, on the wrong pages, or cut in two by a chunk boundary."""
    page_text = {page.page_number: page.text for page in pages}
    document = " ".join(page_text.values())
    problems = []
    for question in questions:
        listed = " ".join(page_text.get(number, "") for number in question.pages)
        for index, snippet in enumerate(question.evidence):
            label = f"{question.id} evidence {index}"
            if not matched_snippets(document, [snippet]):
                problems.append(f"{label}: not found in the document: {snippet!r}")
            elif not matched_snippets(listed, [snippet]):
                problems.append(f"{label}: found, but not on pages {question.pages}")
            elif not any(matched_snippets(chunk.text, [snippet]) for chunk in chunks):
                problems.append(f"{label}: crosses a chunk boundary, so no single chunk contains it")
    return problems