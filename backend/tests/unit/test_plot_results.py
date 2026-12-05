from scripts.plot_results import plot_all


def test_every_chart_is_drawn_from_the_committed_results(tmp_path):
    paths = plot_all(figures_dir=tmp_path)
    assert [path.name for path in paths] == [
        "retrieval_recall_at_k.png", "retrieval_metrics.png", "retrieval_by_question.png",
        "top_scores.png", "generation_quality.png",
    ]
    assert all(path.stat().st_size > 10_000 for path in paths)