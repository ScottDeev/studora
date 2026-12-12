"""Usage and cost per tier and request type over the last few days, from the `usage` records.

    uv run python -m scripts.usage_report            # the last 7 days
    uv run python -m scripts.usage_report --days 30

Reads whichever store DATA_BACKEND points at; with "firestore", that's your real project.
"""
import argparse
from datetime import UTC, datetime, timedelta

from rich.console import Console
from rich.table import Table

from app.repositories.usage import get_usage_repository
from app.services.usage import summarize_usage


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--days", type=int, default=7, help="how many days back to include (default 7)")
    args = parser.parse_args()

    start = datetime.now(UTC) - timedelta(days=args.days)
    period = "day" if args.days == 1 else f"{args.days} days"
    lines = summarize_usage(get_usage_repository().since(start))
    console = Console()
    if not lines:
        console.print(f"No model calls in the last {period}.")
        return

    table = Table(title=f"Model usage, last {period}")
    for column in ("Tier", "Request", "Calls", "Users", "Input tokens", "Output tokens", "Median latency",
                   "Est. cost (USD)"):
        table.add_column(column, justify="left" if column in ("Tier", "Request") else "right")
    for line in lines:
        unknown = f" ({line.calls_without_cost} unpriced)" if line.calls_without_cost else ""
        table.add_row(line.model_tier, line.request_type, str(line.calls), str(line.users),
                      f"{line.input_tokens:,}", f"{line.output_tokens:,}", f"{line.median_latency_ms / 1000:.1f}s",
                      f"{line.estimated_cost:.4f}{unknown}")
    console.print(table)
    console.print(f"Total estimated cost: ${sum(line.estimated_cost for line in lines):.4f}")


if __name__ == "__main__":
    main()
