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
- LiteLLM's cost estimate depends on a price table it downloads at import, with a bundled,
  older fallback: one call was priced at $0.075/$0.30 per M ($0.000207), the rest at Groq's
  current $0.17/$0.36 ($0.000439 for the same 2,381 + 94 tokens). Cost is now calculated from
  tokens x the published prices in settings, which needs no network and is reproducible.
- Abstaining used more reasoning than answering (17 vs 8 tokens), but at `low` reasoning is
  under 1% of tokens; the prompt (about 2,400 tokens of context) is about 96%.
- World Cup scored 0.503 against a three-document dev index (attention.pdf, p. 8), versus
  0.44 against the eval's one-document index. The relevance floor depends on the collection;
  the prompt layer caught it.

## 2026-12-05 · Faithfulness judge validation (gpt-oss-120b, reasoning medium, temperature 0)

- Real answer (powerhouse): 2/2 sentences supported, confirmed by hand against p. 11.
- Planted answer: 3 sentences, verdicts ✓ ✗ ✗ as expected. It rejected a claim that is in the
  chapter but not in the retrieved sources (SER calcium storage), and a claim that is true
  biology but absent from the chapter (maternal inheritance of mitochondrial DNA).
- 4/4 agreement with known verdicts. Small sample; a calibration set will run with every
  generation eval.

## 2026-12-05 · Generation baseline (gpt-oss-20b low, judge gpt-oss-120b medium)

Results: `results/20261205T211040Z_generation-baseline.json` (v1, commit 50adadd) and
`results/20261205T214311Z_generation-baseline-v2.json` (v2, commit 602b118, with the fixes below)

- Abstention (both runs): 3/3 correct, 0 missed; meiosis and apoptosis caught by the prompt,
  World Cup by the score floor. 1 false abstention (q13), caused by retrieval: the evidence chunk
  was never retrieved, so the generator correctly said it was not in the sources.
- v1 found a bug: gpt-oss sometimes cites with wide brackets (【1】), which were neither resolved
  nor checked. Fixed by normalising brackets before resolving citations. Coverage 0.49 to 0.65 in v2
  (partly the fix, partly different answers). Judge retry with a correction: judge errors 1 to 0.
- Faithfulness 0.95 (v1) vs 0.87 (v2) with no change that affects claims. Sources: the generator
  wrote different answers (q09, q11 added unsupported detail), and the judge reversed its verdict
  on a near-identical borderline inference (q08: "not in prokaryotes"). **Run-to-run variance is
  about 0.08; single-run differences under about 0.1 are treated as noise.**
- Main finding: when retrieval delivers partial evidence (synthesis), the generator fills gaps from
  its own knowledge (q14: bacterial origin, circular chromosome) instead of saying the sources are
  incomplete. Synthesis faithfulness 0.69 to 0.75, the lowest category.
- Calibration 12/12 in both runs. The planted errors are clear-cut; borderline inferences are not
  covered yet.
- Cost about $0.0115 per 27-question run (about $0.0004 per question); context is 96% of tokens.
