# 001: PDF text extraction and header/footer removal

**Status:** Accepted · **Date:** 2026-12-05

## Context

Studora indexes user-uploaded PDFs. Running headers, footers and page numbers repeat on every page
and pollute chunks. Layouts vary: textbooks, LaTeX papers, slide decks and Google Docs exports.

## Decision

- Extract with PyMuPDF `get_text("blocks")`: each block is roughly a paragraph and carries its position.
- Clean each block: NFKC normalisation, remove invisible characters, join wrapped lines,
  keep the hyphen when a line ends in `-`.
- Remove headers and footers by **repetition**: a block lying entirely in the top or bottom 8% of the page
  whose text (digits masked) appears on at least 30% of pages, and at least 3 pages.
- Reject PDFs where fewer than 50% of pages have at least 50 characters (treated as scanned; no OCR in MVP).

## Evidence

Measured on 4 layouts with `scripts/inspect_layout.py`:

| PDF                         | Fixed 50 pt margins                                      | Repetition rule |
| --------------------------- | -------------------------------------------------------- | --------------- |
| OpenStax Biology ch. 4      | Works; chapter title only 4.6 pt from being cut          | Works           |
| "Attention Is All You Need" | Works by luck (a one-off line ends exactly at the limit) | Works           |
| CS231n slides (720×405)     | **Deletes every slide title**                            | Keeps titles    |
| Google Docs export          | Works                                                    | Works           |

## Alternatives considered

- **Fixed margins:** calibrated on one PDF; silently deletes content on other layouts.
- **Per-document-type strategies:** needs a classifier, endless categories, more failure modes.
- **Markdown conversion (pymupdf4llm):** deferred to a Phase 5 experiment against this baseline.

## Known limitations

- OpenStax odd-page headers include the section name, so they repeat too rarely and stay in the text.
- Words split across lines in LaTeX keep their hyphen (`transduc-tion`).
- Sparse slide decks could be misread as scanned.
- Mathematical notation is flattened (subscripts are lost).

## Monitoring (added 2026-12-05)

Each ingested document gets an extraction report (pages, low-text pages, characters kept and removed,
longest removed block) with warnings, so unusual results are flagged automatically.

- **Removed-share warning rejected:** a 15% "share of text removed" threshold fired on the CS231n slides
  (17%), but inspection showed only the footer and date/slide-number blocks were removed. Slides have
  ~260 characters per page, so a normal footer is a large share. The share depends on text density, not
  on whether body text was removed.
- **Adopted:** warn when any removed block is longer than 150 characters. Headers and footers measured
  22–45 characters; body paragraphs are hundreds.
- **Accepted gap:** short body text repeated at the page edge on ≥30% of pages would not be flagged.
