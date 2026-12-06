"""Draw charts from the evaluation result files into evaluation/figures/ (PNG, for EXPERIMENTS.md and the README)."""
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")  # draw straight to files; never open a window
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.colors import LinearSegmentedColormap  # noqa: E402

from app.core.config import get_settings  # noqa: E402
from app.evaluation.dataset import load_dataset  # noqa: E402
from app.evaluation.results import RESULTS_DIR  # noqa: E402

FIGURES_DIR = RESULTS_DIR.parent / "figures"
DATASETS_DIR = RESULTS_DIR.parent / "datasets"
REPORT_K = 5
MAX_RUNS = 3    # the palette is validated colour-blind safe for at most 3 series together

SERIES = ["#257de0", "#f47230", "#00b894"]   # categorical slots 1-3, always in this order: blue, orange, aqua
BLUE_RAMP = ["#cce3fd", "#9dc8f7", "#6aabf1", "#338ced", "#2370cd", "#1757ac", "#0e3d7e"]   # one hue, light to dark
INK, INK_SECONDARY = "#191919", "#666666"
GRID, AXIS, SURFACE = "#e7e7e7", "#c2c2c2", "#ffffff"

STYLE = {
    "font.family": "sans-serif", "font.size": 9,
    "axes.edgecolor": AXIS, "axes.labelcolor": INK_SECONDARY, "axes.titlecolor": INK, "axes.titlesize": 11,
    "axes.spines.top": False, "axes.spines.right": False,
    "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.6, "axes.axisbelow": True,
    "xtick.color": INK_SECONDARY, "ytick.color": INK_SECONDARY,
    "legend.frameon": False, "figure.facecolor": SURFACE, "figure.dpi": 150, "savefig.bbox": "tight",
}


def load_runs(results_dir: Path) -> tuple[list[dict], list[dict]]:
    """Read every result file, oldest first, and keep the latest few retrieval and generation runs.

    Other kinds of run (such as conversation evals) are skipped: these charts don't cover them.
    """
    retrieval, generation = [], []
    for path in sorted(results_dir.glob("*.json")):
        run = json.loads(path.read_text(encoding="utf-8"))
        if "outcomes" in run["summary"]:
            generation.append(run)
        elif "overall" in run["summary"]:
            retrieval.append(run)
    return retrieval[-MAX_RUNS:], generation[-MAX_RUNS:]


def save(fig: plt.Figure, path: Path) -> Path:
    """Write the figure as a PNG and free its memory."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path)
    plt.close(fig)
    return path


def spread(values: list[float], gap: float) -> list[float]:
    """Nudge label positions apart so no two are closer than gap, keeping their order."""
    order = sorted(range(len(values)), key=lambda i: values[i])
    placed = list(values)
    for lower, upper in zip(order, order[1:]):
        placed[upper] = max(placed[upper], placed[lower] + gap)
    return placed


def short(text: str, limit: int = 24) -> str:
    """Shorten a question to fit beside a dot."""
    return text if len(text) <= limit else text[: limit - 1] + "…"


def plot_recall_at_k(runs: list[dict], path: Path) -> Path:
    """One line per retrieval run: overall recall at each K."""
    ks = runs[0]["config"]["ks"]
    fig, ax = plt.subplots(figsize=(6.5, 4))
    endpoints = []
    for colour, run in zip(SERIES, runs):
        recall = [run["summary"]["overall"][str(k)]["recall"] for k in ks]
        ax.plot(ks, recall, color=colour, linewidth=2, marker="o", markersize=6, label=run["label"], zorder=3)
        endpoints.append(recall[-1])
    for run, value, y in zip(runs, endpoints, spread(endpoints, 0.05)):
        ax.annotate(f"{run['label']} {value:.2f}", xy=(ks[-1], value), xytext=(ks[-1] + 0.4, y),
                    color=INK, va="center")
    ax.set_xticks(ks)
    ax.set_xlim(0.5, ks[-1] + 3.5)
    ax.set_ylim(0, 1.05)
    ax.set_xlabel("K (chunks retrieved)")
    ax.set_ylabel("Recall@K (share of evidence found)")
    ax.set_title("Retrieval recall by K", loc="left")
    ax.legend(loc="lower right")
    return save(fig, path)


def plot_retrieval_metrics(runs: list[dict], path: Path, k: int = REPORT_K) -> Path:
    """Recall, MRR and nDCG at k for each run, side by side on one 0-1 axis (precision left out: low ceiling)."""
    metrics = [("recall", f"Recall@{k}"), ("reciprocal_rank", f"MRR@{k}"), ("ndcg", f"nDCG@{k}")]
    width = 0.8 / len(runs)
    fig, ax = plt.subplots(figsize=(6.5, 4))
    for index, (colour, run) in enumerate(zip(SERIES, runs)):
        scores = run["summary"]["overall"][str(k)]
        values = [scores[key] for key, _ in metrics]
        offset = (index - (len(runs) - 1) / 2) * width
        bars = ax.bar([x + offset for x in range(len(metrics))], values, width=width - 0.03,
                      color=colour, label=run["label"], zorder=3)
        ax.bar_label(bars, fmt="%.2f", fontsize=8, color=INK, padding=2)
    ax.set_xticks(range(len(metrics)), [label for _, label in metrics])
    ax.set_ylim(0, 1.1)
    ax.grid(axis="x", visible=False)
    ax.set_ylabel("Score (0-1)")
    ax.set_title(f"Retrieval metrics at K={k} (overall)", loc="left")
    ax.legend(loc="upper right", ncol=len(runs))
    return save(fig, path)


def plot_question_heatmap(runs: list[dict], path: Path, k: int = REPORT_K) -> Path:
    """Questions down, runs across, each cell coloured by that question's recall@k."""
    rows = [question for question in runs[0]["questions"] if not question["should_abstain"]]
    lookups = [{question["id"]: question for question in run["questions"]} for run in runs]
    values = [[lookup[row["id"]]["scores"][str(k)]["recall"] for lookup in lookups] for row in rows]

    fig, ax = plt.subplots(figsize=(2.4 + 1.4 * len(runs), 0.3 * len(rows) + 1.6))
    mesh = ax.pcolormesh(values, cmap=LinearSegmentedColormap.from_list("recall", BLUE_RAMP),
                         vmin=0, vmax=1, edgecolors=SURFACE, linewidth=2)
    ax.invert_yaxis()
    ax.set_xticks([i + 0.5 for i in range(len(runs))], [run["label"] for run in runs])
    ax.set_yticks([i + 0.5 for i in range(len(rows))], [f"{row['id']} {row['category']}" for row in rows])
    ax.xaxis.tick_top()
    ax.tick_params(length=0)
    ax.grid(False)
    for spine in ax.spines.values():
        spine.set_visible(False)
    for row_number, row_values in enumerate(values):
        for column, value in enumerate(row_values):
            if value < 1:
                ax.text(column + 0.5, row_number + 0.5, f"{value:.2f}", ha="center", va="center",
                        fontsize=8, color=INK if value < 0.6 else SURFACE)
    fig.colorbar(mesh, ax=ax, shrink=0.5, label=f"Recall@{k}")
    ax.set_title(f"Recall@{k} per question (cells without a number are 1.00)", loc="left", pad=30)
    return save(fig, path)


def plot_top_scores(run: dict, floor: float, path: Path) -> Path:
    """Each question's top retrieval score, answerable and unanswerable apart, with the relevance floor."""
    questions = {question.id: question.question for question in load_dataset(DATASETS_DIR / run["config"]["dataset"])}
    fig, ax = plt.subplots(figsize=(7.5, 2.8))
    for row, (name, abstain, colour) in enumerate([("answerable", False, SERIES[0]), ("unanswerable", True, SERIES[1])]):
        group = [q for q in run["questions"] if q["should_abstain"] == abstain and q["top_score"] is not None]
        ys = [row if abstain else row + (i % 3 - 1) * 0.12 for i in range(len(group))]
        ax.scatter([q["top_score"] for q in group], ys, s=55, color=colour, edgecolors=SURFACE,
                   linewidths=1.5, zorder=3, label=name)
        if abstain:
            for i, (question, y) in enumerate(zip(group, ys)):
                ax.annotate(short(questions[question["id"]], limit=50), (question["top_score"], y),
                            xytext=(5, 9 if i % 2 == 0 else -15), textcoords="offset points",
                            ha="left", fontsize=8, color=INK)
    ax.axvline(floor, color=INK_SECONDARY, linewidth=1, zorder=2)
    ax.annotate(f"relevance floor {floor}", (floor, -0.55), xytext=(4, 0), textcoords="offset points",
                fontsize=8, color=INK_SECONDARY)
    ax.set_yticks([0, 1], ["answerable", "unanswerable"])
    ax.set_ylim(-0.6, 1.6)
    ax.grid(axis="y", visible=False)
    ax.set_xlabel("Top retrieval score (cosine similarity)")
    ax.set_title(f"Top retrieval score per question ({run['label']})", loc="left")
    return save(fig, path)


def plot_generation_quality(runs: list[dict], path: Path) -> Path:
    """Faithfulness and citation coverage by category, one bar per run, side by side."""
    metrics = [("faithfulness", "Faithfulness"), ("citation_coverage", "Citation coverage")]
    categories = list(runs[0]["summary"]["faithfulness"])
    width = 0.8 / len(runs)
    fig, axes = plt.subplots(1, 2, figsize=(12, 4.2), sharey=True)
    for ax, (key, title) in zip(axes, metrics):
        for index, (colour, run) in enumerate(zip(SERIES, runs)):
            values = [run["summary"][key].get(name, float("nan")) for name in categories]
            offset = (index - (len(runs) - 1) / 2) * width
            bars = ax.bar([x + offset for x in range(len(categories))], values, width=width - 0.03,
                          color=colour, label=run["label"], zorder=3)
            ax.bar_label(bars, labels=[f"{v:.2f}" if i == 0 else "" for i, v in enumerate(values)],
                         fontsize=8, color=INK, padding=2)
        ax.set_xticks(range(len(categories)), categories, rotation=25, ha="right")
        ax.set_ylim(0, 1.1)
        ax.grid(axis="x", visible=False)
        ax.set_title(title, loc="left")
    axes[0].set_ylabel("Mean score (0-1)")
    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="upper right", ncol=len(runs))
    fig.suptitle("Generation quality by category", x=0.01, ha="left", color=INK, fontsize=12)
    return save(fig, path)


def plot_all(results_dir: Path = RESULTS_DIR, figures_dir: Path = FIGURES_DIR) -> list[Path]:
    """Draw every chart the available results allow and return the files written."""
    plt.rcParams.update(STYLE)
    retrieval, generation = load_runs(results_dir)
    paths = []
    if retrieval:
        paths.append(plot_recall_at_k(retrieval, figures_dir / "retrieval_recall_at_k.png"))
        paths.append(plot_retrieval_metrics(retrieval, figures_dir / "retrieval_metrics.png"))
        paths.append(plot_question_heatmap(retrieval, figures_dir / "retrieval_by_question.png"))
        paths.append(plot_top_scores(retrieval[0], get_settings().min_relevance_score, figures_dir / "top_scores.png"))
    if generation:
        paths.append(plot_generation_quality(generation, figures_dir / "generation_quality.png"))
    return paths


if __name__ == "__main__":
    for path in plot_all():
        print(f"Wrote {path.relative_to(RESULTS_DIR.parents[1])}")