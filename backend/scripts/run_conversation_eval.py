"""Run the conversation eval: score follow-up rewriting for retrieval and check small-talk replies, then save and report."""
import argparse
import time
from pathlib import Path

from pydantic import BaseModel
from rich.console import Console
from rich.markup import escape
from rich.table import Table

from app.core.config import get_settings
from app.evaluation.conversations import (
    K, KindSummary, RewriteResult, SmallTalkResult, evaluate_rewrite, evaluate_small_talk, load_cases,
    summarize_rewrites,
)
from app.evaluation.dataset import load_dataset
from app.evaluation.index import eval_index
from app.evaluation.results import git_commit, save_run, utc_now
from app.llm.client import LLMClient
from app.rag.chunking import CHUNK_OVERLAP, CHUNK_SIZE

DEFAULT_PAUSE_SECONDS = 3.0    # rewrite calls are small; a short pause keeps a run under 8K tokens/min

console = Console()


class ConversationRun(BaseModel):
    """One conversation eval run: what was tested, with which model and code, and every result."""

    label: str
    created_at: str
    git_commit: str
    model: str
    dataset: str
    cases_file: str
    k: int
    summary: dict[str, KindSummary]
    small_talk_passed: int
    rewrites: list[RewriteResult]
    small_talk: list[SmallTalkResult]


def run(dataset_path: Path, cases_path: Path, pdf_path: Path, label: str, pause: float) -> ConversationRun:
    questions = load_dataset(dataset_path)
    by_id = {question.id: question for question in questions}
    cases = load_cases(cases_path, questions)
    llm = LLMClient()
    rewrites, small_talk = [], []
    with eval_index(questions, pdf_path, CHUNK_SIZE, CHUNK_OVERLAP) as index:
        for number, case in enumerate(cases, start=1):
            console.print(f"[dim]{number}/{len(cases)} {case.id} {escape(case.message)}[/dim]")
            if case.kind == "small_talk":
                small_talk.append(evaluate_small_talk(case, index.retrieve, llm))
            else:
                rewrites.append(evaluate_rewrite(case, by_id[case.target], index.retrieve, index.chunks, llm))
            if number < len(cases):
                time.sleep(pause)
    return ConversationRun(
        label=label, created_at=utc_now(), git_commit=git_commit(), model=get_settings().llm_model,
        dataset=dataset_path.name, cases_file=cases_path.name, k=K, summary=summarize_rewrites(rewrites),
        small_talk_passed=sum(result.passed for result in small_talk), rewrites=rewrites, small_talk=small_talk,
    )


def print_report(result: ConversationRun) -> None:
    summary = Table(title=f"Search with the raw message vs its rewrite (evidence recall@{result.k})")
    for column in ("kind", "cases", "rewritten", "raw", "rewrite"):
        summary.add_column(column)
    for kind, item in result.summary.items():
        summary.add_row(kind, str(item.cases), str(item.rewritten), f"{item.raw_recall:.2f}", f"{item.rewrite_recall:.2f}")
    console.print(summary)

    cases = Table(title="Each follow-on message")
    for column in ("id", "message", "searched for", "raw", "rewrite"):
        cases.add_column(column)
    for item in result.rewrites:
        searched = escape(item.search_query) if item.rewritten else "[dim](unchanged)[/dim]"
        cases.add_row(item.id, escape(item.message), searched, f"{item.raw_recall:.2f}", f"{item.rewrite_recall:.2f}")
    console.print(cases)

    console.print(f"\nSmall talk: {result.small_talk_passed}/{len(result.small_talk)} replied plainly "
                  "(no abstention, no citations, no general-knowledge label)")
    for item in result.small_talk:
        mark = "[green]✓[/green]" if item.passed else "[red]✗[/red]"
        console.print(f"  {mark} {escape(item.message)!s:22} → {escape(item.reply[:80])}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dataset", type=Path, help="the question dataset the cases point into")
    parser.add_argument("cases", type=Path, help="the conversation cases (.jsonl)")
    parser.add_argument("pdf", type=Path, help="the PDF the dataset was written for")
    parser.add_argument("--label", default="conversations", help="short name for this run, used in the file name")
    parser.add_argument("--pause", type=float, default=DEFAULT_PAUSE_SECONDS, help="seconds between cases")
    args = parser.parse_args()

    result = run(args.dataset, args.cases, args.pdf, args.label, args.pause)
    print_report(result)
    console.print(f"\nSaved {save_run(result, args.label)}")