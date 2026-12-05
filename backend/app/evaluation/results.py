"""Save evaluation runs as versioned JSON, stamped with the code version that produced them."""
import subprocess
from datetime import datetime, timezone
from pathlib import Path

from pydantic import BaseModel

RESULTS_DIR = Path(__file__).resolve().parents[2] / "evaluation" / "results"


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


def utc_now() -> str:
    """The current time in UTC, to the second, for the created_at field of a run."""
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def save_run(run: BaseModel, label: str) -> Path:
    """Write a run to results/<UTC timestamp>_<label>.json and return the path."""
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    path = RESULTS_DIR / f"{stamp}_{label}.json"
    path.write_text(run.model_dump_json(indent=2), encoding="utf-8")
    return path