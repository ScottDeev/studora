"""Run the retrieval evaluation: build a fresh index for one configuration, score every question, save the results."""
import argparse
from collections import Counter
from pathlib import Path

from pydantic import BaseModel

from app.core.config import get_settings
from app.evaluation.dataset import load_dataset
from app.evaluation.evidence import check_evidence
from app.evaluation.metrics import RetrievalScores
from app.evaluation.runner import KS, QuestionResult, ScoreGap, evaluate_question, score_gap, summarize
from app.rag.chunking import CHUNK_OVERLAP, CHUNK_SIZE
from app.evaluation.index import eval_index
from app.evaluation.results import git_commit, save_run, utc_now

REPORT_K = 5


class RunConfig(BaseModel):
    """Everything that decides the scores; two runs are comparable only if you know what differed."""

    dataset: str
    document: str
    embedding_model: str
    chunk_size: int
    chunk_overlap: int
    ks: list[int]


class EvalRun(BaseModel):
    """One evaluation run, saved as JSON."""

    label: str
    created_at: str
    git_commit: str
    config: RunConfig
    chunk_count: int
    summary: dict[str, dict[int, RetrievalScores]]
    score_gap: ScoreGap | None
    questions: list[QuestionResult]



def run_eval(dataset_path: Path, pdf_path: Path, label: str, chunk_size: int, chunk_overlap: int) -> EvalRun:
    """Index the PDF with this configuration in a throwaway store and score every question."""
    questions = load_dataset(dataset_path)
    with eval_index(questions, pdf_path, chunk_size, chunk_overlap) as index:
        results = [evaluate_question(question, index.retrieve, index.chunks) for question in questions]

    return EvalRun(
        label=label,
        created_at=utc_now(),
        git_commit=git_commit(),
        config=RunConfig(
            dataset=dataset_path.name,
            document=pdf_path.name,
            embedding_model=index.embedding_model,
            chunk_size=chunk_size,
            chunk_overlap=chunk_overlap,
            ks=list(KS),
        ),
        chunk_count=len(index.chunks),
        summary=summarize(results),
        score_gap=score_gap(results),
        questions=results,
    )

def print_report(run: EvalRun) -> None:
    """Print the headline numbers, the per-category table, misses and abstention signals."""
    config = run.config
    print(f"\n{run.label} · {config.embedding_model} · chunks {config.chunk_size}/{config.chunk_overlap} tokens"
          f" · {run.chunk_count} chunks · commit {run.git_commit}")

    overall = run.summary["overall"]
    print("\nRecall by K:  " + "   ".join(f"@{k} {overall[k].recall:.2f}" for k in config.ks))

    counts = Counter(q.category for q in run.questions if not q.should_abstain)
    counts["overall"] = sum(counts.values())
    k = REPORT_K
    print(f"\n{'category':<12}{'n':>4}{f'recall@{k}':>11}{f'prec@{k}':>9}{f'MRR@{k}':>8}{f'nDCG@{k}':>9}")
    for name, by_k in run.summary.items():
        s = by_k[k]
        print(f"{name:<12}{counts[name]:>4}{s.recall:>11.2f}{s.precision:>9.2f}{s.reciprocal_rank:>8.2f}{s.ndcg:>9.2f}")

    misses = [q for q in run.questions if not q.should_abstain and q.scores[k].recall < 1]
    print(f"\nIncomplete at K={k} ({len(misses)}):")
    for q in misses:
        print(f"  {q.id} {q.category:<11} recall {q.scores[k].recall:.2f}  retrieved chunks {q.retrieved_chunks[:k]}")

    print("\nTop scores of unanswerable questions:")
    for q in run.questions:
        if q.should_abstain:
            print(f"  {q.id} {q.top_score:.3f}")
    if run.score_gap:
        gap = run.score_gap
        print(f"Lowest answerable top score {gap.lowest_answerable:.3f} · highest unanswerable"
              f" {gap.highest_unanswerable:.3f} · separable by a threshold: {gap.separable}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dataset", type=Path, help="path to a .jsonl dataset")
    parser.add_argument("pdf", type=Path, help="path to the PDF the dataset was written for")
    parser.add_argument("--label", default="baseline", help="short name for this run, used in the file name")
    parser.add_argument("--chunk-size", type=int, default=CHUNK_SIZE)
    parser.add_argument("--chunk-overlap", type=int, default=CHUNK_OVERLAP)
    args = parser.parse_args()

    run = run_eval(args.dataset, args.pdf, args.label, args.chunk_size, args.chunk_overlap)
    print_report(run)

    path = save_run(run, args.label)
    print(f"\nSaved {path.name}")