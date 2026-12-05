# Retrieval experiments

Dataset `bio_ch4_v0.jsonl` (24 answerable, 3 unanswerable). Each question is about 0.04 of an
overall score, so differences under about 0.08 (two questions) are treated as noise.

## 2026-12-05 · Baseline: bge-small-en-v1.5, 450/75-token chunks

Result: `results/20261205T141210Z_baseline.json` (commit 59362b1)

- Recall@1 0.47, Recall@5 0.88, Recall@10 0.90; MRR@5 0.70; nDCG@5 0.72.
- Most misses are ranking misses (the hit is at rank 2 to 5), which points to a reranker.
- q08 (Table 4.1 row) is never retrieved: flattened table rows embed poorly (markdown experiment).
- q13 (microvilli) is diluted inside a 424-token chunk about the plasma membrane.
- Abstention: on-topic unanswerable questions (meiosis 0.73, apoptosis 0.71) score above the
  lowest answerable ones (0.63), so a score threshold cannot separate them. A low floor (about 0.5)
  catches off-topic questions (World Cup 0.44); the grounded prompt must handle the rest.

## 2026-12-05 · Chunk size 250/75

Result: `results/20261205T141334Z_chunks-250.json`

- Recall@5 0.81 (-0.07), MRR@5 0.73 (+0.03). Conceptual improved (q13 0 to 0.5); synthesis fell
  0.75 to 0.54 (q14, q16, q22, q23 lost evidence across more chunks).
- At an equal context budget (250 @ K=10 vs 450 @ K=5, about 2,300 tokens) recall is the same
  (0.88) and MRR is within noise.
- **Decision:** keep 450. Same quality per context token with half the chunks. Revisit with
  small-to-big retrieval.

## 2026-12-05 · Generation: first observations (gpt-oss-20b on Groq, reasoning low)

- Reasoning tokens are included in completion_tokens (probe: 31 completion, 21 reasoning).
- LiteLLM's cost estimate for this model varies for identical token counts ($0.000207 vs
  $0.000439 for 2,381 + 94 tokens). Cost will be calculated as tokens x published price.
- Abstaining used more reasoning than answering (17 vs 8 tokens), but at `low` reasoning is
  under 1% of tokens; the prompt (about 2,400 tokens of context) is about 96%.
- World Cup scored 0.503 against a three-document dev index (attention.pdf, p. 8), versus
  0.44 against the eval's one-document index. The relevance floor depends on the collection;
  the prompt layer caught it.
