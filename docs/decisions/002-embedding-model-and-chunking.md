# 002: Embedding model and chunking

**Status:** Accepted · **Date:** 2026-12-05

## Context

The PRD names `all-MiniLM-L6-v2` and the Tech Spec names `BAAI/bge-small-en-v1.5` as the baseline
embedding model. Both documents set chunks at ~700 tokens with ~100 overlap. Embedding models silently
truncate input beyond their maximum length, so any text past the limit is invisible to retrieval.

| Model             | Max input                               |
| ----------------- | --------------------------------------- |
| all-MiniLM-L6-v2  | 256 tokens                              |
| bge-small-en-v1.5 | 512 tokens (including 2 special tokens) |

A 700-token chunk loses ~2/3 of its text to MiniLM and ~1/4 to bge-small.

## Decision

- **Embedding model:** `BAAI/bge-small-en-v1.5` (384 dimensions; stronger retrieval than MiniLM at a similar size).
- **Chunk size:** at most 450 tokens, counted with the model's own tokenizer (headroom under 512).
- **Overlap:** ~75 tokens, made of whole trailing sentences; reduced when needed so no chunk exceeds the limit.
- **Unit:** sentences, packed greedily; chunks keep paragraph breaks and may span pages
  (`page_start` / `page_end` instead of the Tech Spec's single `page_number`).

## Evidence

OpenStax Biology ch. 4 (32 pages): 47 chunks, 388–450 tokens each (average 435);
overlap verified between consecutive chunks.

## Changes to the experiment plan

- PRD §7.5 "500 vs 700 tokens" is not possible with bge-small. Replaced by **250 vs 450 tokens**.
- Longer chunks (700–1000 tokens) move to the **embedding-model experiment**, paired with a long-context
  model (e.g. nomic-embed-text-v1.5 or bge-m3).
- Later experiment: small-to-big retrieval (embed small chunks, give the LLM the surrounding passage).

## Known limitations

- The sentence splitter also splits after abbreviations (`Fig. 4`, `e.g.`).
- Token counts are summed per sentence; the joined chunk may differ by a few tokens (covered by the headroom).
- Sentences that cross a page boundary can be interrupted by a figure caption.
