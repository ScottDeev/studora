"""Extract text from PDF files page by page, keeping page numbers for citations."""
import re
import sys
from collections import Counter
from pathlib import Path

import pymupdf
from pydantic import BaseModel, Field, computed_field

from app.rag.cleaning import clean_block

MIN_CHARS_PER_PAGE = 50     # a page with less text than this counts as having no real text
MIN_TEXT_PAGE_RATIO = 0.5   # below this share of text pages, we treat the PDF as scanned
EDGE_ZONE = 0.08            # top and bottom share of the page where running headers and footers sit
MIN_REPEAT_RATIO = 0.3      # an edge text on at least this share of pages is a header or footer...
MIN_REPEAT_PAGES = 3        # ...and on at least this many pages, which protects short documents
TEXT_BLOCK = 0              # PyMuPDF block_type for text (1 means image)
LONG_REMOVED_BLOCK = 150        # characters; headers and footers are short labels, body paragraphs are not
LOW_TEXT_PAGE_WARNING = 0.2     # warn when more than this share of pages have little or no text
DIGITS = re.compile(r"\d+")


class Page(BaseModel):
    """The cleaned body text of one PDF page."""

    page_number: int = Field(description="1-based page number, as a PDF viewer shows it")
    text: str


class TextBlock(BaseModel):
    """One cleaned paragraph of a page, and whether it lies entirely in the top or bottom edge zone."""

    text: str
    at_edge: bool


class ExtractionReport(BaseModel):
    """What extraction did to one document, so unusual results can be spotted and reviewed."""

    page_count: int
    low_text_pages: int
    characters: int
    removed_blocks: int
    removed_characters: int
    longest_removed_block: int

    @computed_field
    @property
    def removed_share(self) -> float:
        """Share of all extracted text that was removed as running headers and footers."""
        total = self.characters + self.removed_characters
        return self.removed_characters / total if total else 0.0

    @computed_field
    @property
    def warnings(self) -> list[str]:
        """Plain-language warnings for anything that suggests extraction went wrong."""
        warnings = []
        if self.longest_removed_block > LONG_REMOVED_BLOCK:
            warnings.append(
                f"a {self.longest_removed_block}-character block was removed as a running header or footer; "
                "that is long enough to be body text, so check it"
            )
        if self.page_count and self.low_text_pages / self.page_count > LOW_TEXT_PAGE_WARNING:
            warnings.append(
                f"{self.low_text_pages} of {self.page_count} pages have little or no text "
                "(figures, slides or scanned pages); their content cannot be searched"
            )
        return warnings


class ExtractedDocument(BaseModel):
    """A document's pages together with the report on how they were extracted."""

    pages: list[Page]
    report: ExtractionReport


class ExtractionError(Exception):
    """The PDF can't be used: it's broken, password-protected or scanned."""


def is_scanned(pages: list[Page]) -> bool:
    """Return True when too few pages have extractable text, which usually means a scanned PDF."""
    if not pages:
        return True
    text_pages = sum(1 for page in pages if len(page.text.strip()) >= MIN_CHARS_PER_PAGE)
    return text_pages / len(pages) < MIN_TEXT_PAGE_RATIO


def read_blocks(page: pymupdf.Page) -> list[TextBlock]:
    """Return a page's text blocks as clean paragraphs, marking those in the edge zones."""
    height = page.rect.height
    blocks = []
    for x0, y0, x1, y1, text, block_no, block_type in page.get_text("blocks"):
        if block_type != TEXT_BLOCK:
            continue
        paragraph = clean_block(text)
        if paragraph:
            at_edge = y1 <= height * EDGE_ZONE or y0 >= height * (1 - EDGE_ZONE)
            blocks.append(TextBlock(text=paragraph, at_edge=at_edge))
    return blocks


def edge_signature(text: str) -> str:
    """Mask numbers so that 'Page 3' and 'Page 4' count as the same footer."""
    return DIGITS.sub("#", text)


def find_running_edges(pages_blocks: list[list[TextBlock]]) -> set[str]:
    """Return the signatures of edge texts that repeat on enough pages to be headers or footers."""
    counts = Counter()
    for blocks in pages_blocks:
        counts.update({edge_signature(block.text) for block in blocks if block.at_edge})
    min_pages = max(MIN_REPEAT_PAGES, MIN_REPEAT_RATIO * len(pages_blocks))
    return {signature for signature, pages in counts.items() if pages >= min_pages}

def is_running_edge(block: TextBlock, running_edges: set[str]) -> bool:
    """True when a block is a running header or footer that should be removed."""
    return block.at_edge and edge_signature(block.text) in running_edges


def page_text(blocks: list[TextBlock], running_edges: set[str]) -> str:
    """Join a page's paragraphs, leaving out its running headers and footers."""
    return "\n\n".join(block.text for block in blocks if not is_running_edge(block, running_edges))

def extract_document(path: Path) -> ExtractedDocument:
    """Read every page of a PDF and report on the extraction. Raise ExtractionError if it's unusable for RAG."""
    try:
        doc = pymupdf.open(path)
    except pymupdf.FileDataError as error:
        raise ExtractionError(f"{path.name} is not a valid PDF") from error

    with doc:
        if doc.needs_pass:
            raise ExtractionError(f"{path.name} is password-protected")
        pages_blocks = [read_blocks(page) for page in doc]

    running_edges = find_running_edges(pages_blocks)
    pages = [
        Page(page_number=index + 1, text=page_text(blocks, running_edges))
        for index, blocks in enumerate(pages_blocks)
    ]
    if is_scanned(pages):
        raise ExtractionError(f"{path.name} has too little extractable text (scanned PDFs are not supported)")

    removed = [block for blocks in pages_blocks for block in blocks if is_running_edge(block, running_edges)]
    report = ExtractionReport(
        page_count=len(pages),
        low_text_pages=sum(1 for page in pages if len(page.text.strip()) < MIN_CHARS_PER_PAGE),
        characters=sum(len(page.text) for page in pages),
        removed_blocks=len(removed),
        removed_characters=sum(len(block.text) for block in removed),
        longest_removed_block=max((len(block.text) for block in removed), default=0),
    )
    return ExtractedDocument(pages=pages, report=report)


def extract_pages(path: Path) -> list[Page]:
    """Read every page of a PDF (use extract_document to also get the extraction report)."""
    return extract_document(path).pages


if __name__ == "__main__":
    pdf_path, page_number = Path(sys.argv[1]), int(sys.argv[2])
    page = extract_pages(pdf_path)[page_number - 1]
    print(f"--- page {page.page_number}: {len(page.text)} characters ---")
    print(page.text)