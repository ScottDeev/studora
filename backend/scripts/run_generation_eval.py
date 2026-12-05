"""Run the generation evaluation: answer every question, judge faithfulness, calibrate the judge, save and report."""
import argparse
import time
from pathlib import Path

from pydantic import BaseModel
from rich.console import Console
from rich.markup import escape
from rich.table import Table

from app.core.config import get_settings
from app.evaluation.calibration import CalibrationResult, load_calibration, run_calibration
from app.evaluation.dataset import load_dataset
from app.evaluation.generation import GenerationResult, GenerationSummary, evaluate_answer, summarize_generation
from app.evaluation.index import eval_index
from app.evaluation.judge import judge_client
from app.evaluation.results import git_commit, save_run, utc_now
from app.llm.client import LLMClient
from app.rag.answering import answer_question
from app.rag.chunking import CHUNK_OVERLAP, CHUNK_SIZE

CALIBRATION_FILE = Path(__file__).resolve().parents[1] / "evaluation" / "datasets" / "judge_calibration_v0.jsonl"
DEFAULT_PAUSE_SECONDS = 30.0   # judge free tier: 8K tokens/min, and a judge call can count up to about 4.6K

console = Console()


class GenerationRunConfig(BaseModel):
    """Everything that decides a generation run's numbers."""

    dataset: str
    document: str
    embedding_model: str
    chunk_size: int
    chunk_overlap: int
    top_k: int
    min_relevance_score: float
    llm_model: str
    llm_reasoning_effort: str | None
    llm_temperature: float
    judge_model: str
    judge_reasoning_effort: str | None
    input_price_per_million: float | None
    output_price_per_million: float | None


class GenerationRun(BaseModel):
    """One generation evaluation run, saved as JSON."""

    label: str
    created_at: str
    git_commit: str
    config: GenerationRunConfig
    summary: GenerationSummary
    calibration: CalibrationResult | None
    questions: list[GenerationResult]


def run_generation_eval(
    dataset_path: Path, pdf_path: Path, label: str, chunk_size: int, chunk_overlap: int,
    pause: float, limit: int | None, calibrate: bool,
) -> GenerationRun:
    """Answer and judge every question against a fresh index, then check the judge on the calibration set."""
    settings = get_settings()
    questions = load_dataset(dataset_path)[:limit]
    generator, judge = LLMClient(), judge_client()

    results = []
    with eval_index(questions, pdf_path, chunk_size, chunk_overlap) as index:
        for number, question in enumerate(questions, start=1):
            answer = answer_question(question.question, index.retrieve, generator)
            result = evaluate_answer(
                question, answer, judge, settings.llm_input_price_per_million, settings.llm_output_price_per_million
            )
            results.append(result)
            console.print(f"[dim]{number}/{len(questions)}[/dim] {question.id} {result.outcome}")
            if number < len(questions) and answer.llm is not None:
                time.sleep(pause)

    calibration = run_calibration(load_calibration(CALIBRATION_FILE), judge) if calibrate else None

    return GenerationRun(
        label=label,
        created_at=utc_now(),
        git_commit=git_commit(),
        config=GenerationRunConfig(
            dataset=dataset_path.name,
            document=pdf_path.name,
            embedding_model=index.embedding_model,
            chunk_size=chunk_size,
            chunk_overlap=chunk_overlap,
            top_k=settings.retrieval_top_k,
            min_relevance_score=settings.min_relevance_score,
            llm_model=generator.model,
            llm_reasoning_effort=generator.reasoning_effort,
            llm_temperature=generator.temperature,
            judge_model=judge.model,
            judge_reasoning_effort=judge.reasoning_effort,
            input_price_per_million=settings.llm_input_price_per_million,
            output_price_per_million=settings.llm_output_price_per_million,
        ),
        summary=summarize_generation(results),
        calibration=calibration,
        questions=results,
    )


def colour(value: float | None, good: float = 0.9, fair: float = 0.7) -> str:
    """A score as rich markup: green at or above good, yellow at or above fair, red below."""
    if value is None:
        return "[dim]n/a[/dim]"
    style = "green" if value >= good else "yellow" if value >= fair else "red"
    return f"[{style}]{value:.2f}[/{style}]"


def issues(result: GenerationResult) -> str:
    """Everything wrong with one answer, in a few words."""
    found = []
    if result.outcome in ("missed_abstention", "false_abstention"):
        found.append(result.outcome.replace("_", " "))
    if result.faithfulness and result.faithfulness.faithfulness < 1:
        unsupported = sum(1 for verdict in result.faithfulness.verdicts if not verdict.supported)
        found.append(f"{unsupported} unsupported sentence(s)")
    if result.invalid_citations:
        found.append(f"invalid citations {result.invalid_citations}")
    if result.judge_error:
        found.append("judge error")
    return "; ".join(found)


def print_report(run: GenerationRun) -> None:
    """Coloured tables: outcomes, quality by category, problem questions, usage and judge calibration."""
    summary, config = run.summary, run.config
    console.rule(f"{run.label} · {config.llm_model} ({config.llm_reasoning_effort}) · "
                 f"judge {config.judge_model} · commit {run.git_commit}")

    outcomes = Table(title="Abstention outcomes")
    outcomes.add_column("outcome")
    outcomes.add_column("count", justify="right")
    styles = {"answered": "green", "correct_abstention": "green", "false_abstention": "yellow",
              "missed_abstention": "red"}
    for outcome, count in summary.outcomes.items():
        style = styles[outcome] if count else "dim"
        outcomes.add_row(f"[{style}]{outcome}[/{style}]", str(count))
    console.print(outcomes)
    console.print(f"Abstentions by layer: {summary.abstention_layers or 'none'}\n")

    quality = Table(title="Answer quality (answers the judge scored)")
    quality.add_column("category")
    for header in ("faithfulness", "citation coverage", "citation precision"):
        quality.add_column(header, justify="right")
    for name in summary.faithfulness | summary.citation_coverage:
        quality.add_row(name, colour(summary.faithfulness.get(name)), colour(summary.citation_coverage.get(name)),
                        colour(summary.citation_precision.get(name)))
    console.print(quality)

    problems = [result for result in run.questions if issues(result)]
    if problems:
        table = Table(title=f"Questions to look at ({len(problems)})")
        for header in ("id", "category", "issue"):
            table.add_column(header)
        for result in problems:
            table.add_row(result.id, result.category, f"[red]{escape(issues(result))}[/red]")
        console.print(table)

    latency = f"{summary.mean_llm_latency_seconds:.2f}s" if summary.mean_llm_latency_seconds else "n/a"
    cost = f"${summary.total_cost_usd:.4f}" if summary.total_cost_usd is not None else "unknown (set prices)"
    console.print(f"Tokens: {summary.prompt_tokens:,} prompt + {summary.completion_tokens:,} completion "
                  f"({summary.reasoning_tokens:,} reasoning) · mean LLM latency {latency} · total cost {cost}")
    console.print(f"Invalid citations: {summary.invalid_citations} · judge errors: {summary.judge_errors}")

    if run.calibration:
        cal = run.calibration
        console.print(f"\nJudge calibration: {colour(cal.agreement, good=0.9, fair=0.8)} agreement "
                      f"on {cal.sentences} sentences")
        for line in cal.disagreements + cal.errors:
            console.print(f"  [red]✗[/red] {escape(line)}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dataset", type=Path, help="path to a .jsonl dataset")
    parser.add_argument("pdf", type=Path, help="path to the PDF the dataset was written for")
    parser.add_argument("--label", default="generation", help="short name for this run, used in the file name")
    parser.add_argument("--chunk-size", type=int, default=CHUNK_SIZE)
    parser.add_argument("--chunk-overlap", type=int, default=CHUNK_OVERLAP)
    parser.add_argument("--pause", type=float, default=DEFAULT_PAUSE_SECONDS,
                        help="seconds to wait after each question that called the LLM (rate limits)")
    parser.add_argument("--limit", type=int, help="only run the first N questions (a cheap trial)")
    parser.add_argument("--skip-calibration", action="store_true", help="don't run the judge calibration set")
    args = parser.parse_args()

    run = run_generation_eval(args.dataset, args.pdf, args.label, args.chunk_size, args.chunk_overlap,
                              args.pause, args.limit, calibrate=not args.skip_calibration)
    print_report(run)
    path = save_run(run, args.label)
    console.print(f"\nSaved {path.name}")