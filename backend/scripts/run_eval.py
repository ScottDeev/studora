"""Run the retrieval evaluation: build a fresh index for one configuration, score every question, save the results."""
import argparse
import subprocess
import tempfile
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

from pydantic import BaseModel

from app.core.config import get_settings
from app.evaluation.dataset import load_dataset
from app.evaluation.evidence import check_evidence
from app.evaluation.metrics import RetrievalScores
from app.evaluation.runner import KS, QuestionResult, ScoreGap, evaluate_question, score_gap, summarize
from app.rag.chunking import CHUNK_OVERLAP, CHUNK_SIZE, chunk_pages, embedding_token_counter
from app.rag.embeddings import Embedder
from app.rag.extraction import extract_pages
from app.rag.vector_store import DocumentInfo, VectorStore

RESULTS_DIR = Path(__file__).resolve().parents[1] / "evaluation" / "results"
EVAL_OWNER = "eval"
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


def git_commit() -> str:
    """The current commit, marked -dirty if tracked files have uncommitted changes."""
    try:
        commit = subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True, check=True
        ).stdout.strip()
        changes = subprocess.run(
            ["git", "status", "--porcelain", "--untracked-files=no"], capture_output=True, text=True, check=True
        ).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return "unknown"
    return f"{commit}-dirty" if changes else commit


def run_eval(dataset_path: Path, pdf_path: Path, label: str, chunk_size: int, chunk_overlap: int) -> EvalRun:
    """Index the PDF with this configuration in a throwaway store and score every question."""
    questions = load_dataset(dataset_path)
    others = sorted({question.document for question in questions} - {pdf_path.name})
    if others:
        raise SystemExit(f"The dataset names documents other than {pdf_path.name}: {others}")

    pages = extract_pages(pdf_path)
    chunks = chunk_pages(pages, embedding_token_counter(), chunk_size=chunk_size, overlap=chunk_overlap)
    problems = check_evidence(questions, pages, chunks)
    if problems:
        raise SystemExit("The dataset doesn't fit this configuration:\n" + "\n".join(problems))

    embedder = Embedder()
    info = DocumentInfo(
        owner_id=EVAL_OWNER, course_id=EVAL_OWNER, document_id=pdf_path.stem, document_name=pdf_path.name
    )
    with tempfile.TemporaryDirectory() as index_dir:
        store = VectorStore(path=Path(index_dir), collection_name="eval")
        vectors = embedder.embed_documents([chunk.text for chunk in chunks])
        store.replace_document(info, chunks, vectors, embedder.model_name)

        def retrieve(question: str, k: int):
            return store.search(embedder.embed_query(question), owner_id=EVAL_OWNER, k=k)

        results = [evaluate_question(question, retrieve, chunks) for question in questions]

    return EvalRun(
        label=label,
        created_at=datetime.now(timezone.utc).isoformat(timespec="seconds"),
        git_commit=git_commit(),
        config=RunConfig(
            dataset=dataset_path.name,
            document=pdf_path.name,
            embedding_model=embedder.model_name,
            chunk_size=chunk_size,
            chunk_overlap=chunk_overlap,
            ks=list(KS),
        ),
        chunk_count=len(chunks),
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

    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    path = RESULTS_DIR / f"{stamp}_{args.label}.json"
    path.write_text(run.model_dump_json(indent=2), encoding="utf-8")
    print(f"\nSaved {path.relative_to(RESULTS_DIR.parents[1])}")