from pathlib import Path

import pymupdf
import pytest

from app.rag.extraction import ExtractionError, ExtractionReport, Page, extract_document, extract_pages, is_scanned

LONG_TEXT = "Mitochondria produce most of the cell's ATP through cellular respiration."
OTHER_TEXT = "Ribosomes are the cellular structures that carry out protein synthesis."


def make_pdf(path: Path, page_texts: list[str]) -> Path:
    """Build a small PDF where each string becomes one page ("" gives a blank page)."""
    with pymupdf.open() as doc:
        for text in page_texts:
            page = doc.new_page()
            if text:
                page.insert_text((72, 72), text)
        doc.save(path)
    return path


def make_layout_pdf(path: Path, pages: list[list[tuple[float, str]]]) -> Path:
    """Build a PDF from (y, text) items per page. y is the text baseline, measured down from the top
    of an A4 page (842 pt tall), so the edge zones are y < 67 at the top and y > 775 at the bottom."""
    with pymupdf.open() as doc:
        for items in pages:
            page = doc.new_page()
            for y, text in items:
                page.insert_text((72, y), text)
        doc.save(path)
    return path


def test_extracts_text_with_one_based_page_numbers(tmp_path):
    pdf = make_pdf(tmp_path / "doc.pdf", [LONG_TEXT, OTHER_TEXT])

    pages = extract_pages(pdf)

    assert [page.page_number for page in pages] == [1, 2]
    assert "Mitochondria" in pages[0].text
    assert "Ribosomes" in pages[1].text


def test_blank_pages_are_kept_with_empty_text(tmp_path):
    pdf = make_pdf(tmp_path / "doc.pdf", [LONG_TEXT, "", OTHER_TEXT])

    pages = extract_pages(pdf)

    assert len(pages) == 3
    assert pages[1].page_number == 2
    assert pages[1].text.strip() == ""


def test_rejects_pdf_without_text(tmp_path):
    pdf = make_pdf(tmp_path / "scanned.pdf", ["", ""])

    with pytest.raises(ExtractionError, match="too little extractable text"):
        extract_pages(pdf)


def test_rejects_file_that_is_not_a_pdf(tmp_path):
    fake = tmp_path / "fake.pdf"
    fake.write_text("this is not a pdf", encoding="utf-8")

    with pytest.raises(ExtractionError, match="not a valid PDF"):
        extract_pages(fake)


@pytest.mark.parametrize(
    ("texts", "expected"),
    [
        ([LONG_TEXT, LONG_TEXT], False),
        ([LONG_TEXT, ""], False),       # exactly half the pages have text: accepted
        ([LONG_TEXT, "", ""], True),
        (["", ""], True),
        (["Fig. 1"], True),             # some text, but below MIN_CHARS_PER_PAGE
        ([], True),
    ],
)
def test_is_scanned(texts, expected):
    pages = [Page(page_number=index + 1, text=text) for index, text in enumerate(texts)]

    assert is_scanned(pages) is expected


def test_drops_headers_and_footers_that_repeat_across_pages(tmp_path):
    pages = [
        [(30, f"Cell Structure {number}"), (300, LONG_TEXT), (820, "Access for free at openstax.org")]
        for number in range(1, 5)
    ]
    pdf = make_layout_pdf(tmp_path / "doc.pdf", pages)

    extracted = extract_pages(pdf)

    assert [page.text for page in extracted] == [LONG_TEXT] * 4


def test_keeps_edge_text_that_appears_only_once(tmp_path):
    pages = [[(300, LONG_TEXT)] for _ in range(4)]
    pages[0].insert(0, (30, "Chapter 4 Cell Structure"))
    pdf = make_layout_pdf(tmp_path / "doc.pdf", pages)

    extracted = extract_pages(pdf)

    assert extracted[0].text == f"Chapter 4 Cell Structure\n\n{LONG_TEXT}"


def test_short_documents_keep_their_edge_text(tmp_path):
    pages = [[(300, LONG_TEXT), (820, "Access for free at openstax.org")] for _ in range(2)]
    pdf = make_layout_pdf(tmp_path / "doc.pdf", pages)

    extracted = extract_pages(pdf)

    assert "Access for free at openstax.org" in extracted[0].text

def test_report_counts_removed_headers_and_footers(tmp_path):
    pages = [
        [(30, f"Cell Structure {number}"), (300, LONG_TEXT), (820, "Access for free at openstax.org")]
        for number in range(1, 5)
    ]
    pdf = make_layout_pdf(tmp_path / "doc.pdf", pages)

    report = extract_document(pdf).report

    assert report.removed_blocks == 8
    assert report.characters == 4 * len(LONG_TEXT)
    assert report.longest_removed_block == len("Access for free at openstax.org")
    assert report.warnings == []


def test_clean_document_has_no_warnings(tmp_path):
    pdf = make_pdf(tmp_path / "doc.pdf", [LONG_TEXT, OTHER_TEXT])

    report = extract_document(pdf).report

    assert report.removed_blocks == 0
    assert report.warnings == []


def test_report_warns_about_pages_without_text(tmp_path):
    pdf = make_pdf(tmp_path / "doc.pdf", [LONG_TEXT, LONG_TEXT, LONG_TEXT, ""])

    report = extract_document(pdf).report

    assert report.low_text_pages == 1
    assert any("little or no text" in warning for warning in report.warnings)

def make_report(**overrides) -> ExtractionReport:
    """A normal-looking report, with any field overridden for the case under test."""
    values = {
        "page_count": 10,
        "low_text_pages": 0,
        "characters": 5000,
        "removed_blocks": 20,
        "removed_characters": 600,
        "longest_removed_block": 40,
    }
    return ExtractionReport(**(values | overrides))


def test_short_removed_blocks_do_not_warn_even_when_they_are_a_large_share():
    report = make_report(characters=1000, removed_characters=600)   # ~37% removed, like a sparse slide deck

    assert report.warnings == []


def test_long_removed_block_triggers_a_warning():
    report = make_report(longest_removed_block=400)

    assert any("long enough to be body text" in warning for warning in report.warnings)