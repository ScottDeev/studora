# Evaluation datasets

## bio_ch4_v0.jsonl

- **Source:** OpenStax _Biology 2e_, Chapter 4 "Cell Structure" (CC BY 4.0), https://openstax.org/details/books/biology-2e
- **Document:** `bio_ch4_cells.pdf`, made from the full book PDF with
  `uv run scripts/make_sample_pdf.py Biology-2e.pdf 119 150 bio_ch4_cells.pdf`
- **Page numbers** refer to `bio_ch4_cells.pdf` (1-32), not the printed book.
- **Evidence** snippets are copied from the text produced by `app.rag.extraction`; a chunk is relevant
  when it contains a snippet (case and whitespace ignored).
- **27 questions:** factual 8, conceptual 5, synthesis 4, comparison 5, procedural 2, unanswerable 3.
  q08 and q22 are answered by Table 4.1.
