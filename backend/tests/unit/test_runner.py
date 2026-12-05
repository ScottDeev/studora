from app.evaluation.dataset import EvalQuestion
from app.evaluation.runner import QuestionResult, evaluate_question, score_gap, summarize
from app.evaluation.metrics import RetrievalScores
from app.rag.chunking import Chunk
from app.rag.vector_store import SearchResult


def make_result(text: str, score: float, index: int) -> SearchResult:
    return SearchResult(
        text=text, score=score, document_id="doc", document_name="doc.pdf",
        page_start=1, page_end=1, chunk_index=index,
    )


def make_chunk(text: str, index: int) -> Chunk:
    return Chunk(text=text, chunk_index=index, page_start=1, page_end=1, token_count=len(text.split()))


def answerable(evidence: list[str]) -> EvalQuestion:
    return EvalQuestion(
        id="q01", question="What makes ATP?", category="factual", document="doc.pdf",
        evidence=evidence, pages=[1], reference_answer="Mitochondria.",
    )


def unanswerable() -> EvalQuestion:
    return EvalQuestion(
        id="q02", question="Who won the World Cup?", category="unanswerable", document="doc.pdf",
        reference_answer="Not covered.", should_abstain=True,
    )


CHUNKS = [make_chunk("Cells are small.", 0), make_chunk("Mitochondria make ATP.", 1)]


def fake_retriever(question: str, k: int) -> list[SearchResult]:
    """Always ranks the irrelevant chunk first, the relevant one second."""
    return [make_result("Cells are small.", 0.8, 0), make_result("Mitochondria make ATP.", 0.7, 1)][:k]


def test_scores_answerable_question_at_every_k():
    result = evaluate_question(answerable(["make ATP"]), fake_retriever, CHUNKS, ks=(1, 2))
    assert result.scores[1].recall == 0.0
    assert result.scores[2].recall == 1.0
    assert result.scores[2].reciprocal_rank == 0.5
    assert result.top_score == 0.8
    assert result.retrieved_chunks == [0, 1]


def test_retrieves_once_at_the_largest_k():
    asked = []

    def recording_retriever(question: str, k: int) -> list[SearchResult]:
        asked.append(k)
        return fake_retriever(question, k)

    evaluate_question(answerable(["make ATP"]), recording_retriever, CHUNKS, ks=(1, 3, 5))
    assert asked == [5]


def test_unanswerable_question_records_top_score_but_no_metrics():
    result = evaluate_question(unanswerable(), fake_retriever, CHUNKS, ks=(1, 2))
    assert result.scores == {}
    assert result.top_score == 0.8


def make_question_result(qid: str, category: str, recall: float, top_score: float) -> QuestionResult:
    scores = RetrievalScores(recall=recall, precision=0.0, reciprocal_rank=0.0, ndcg=0.0)
    return QuestionResult(
        id=qid, category=category, should_abstain=category == "unanswerable",
        top_score=top_score, retrieved_chunks=[], scores={} if category == "unanswerable" else {5: scores},
    )


def test_summary_averages_overall_and_per_category_without_unanswerable():
    results = [
        make_question_result("q1", "factual", 1.0, 0.8),
        make_question_result("q2", "factual", 0.0, 0.7),
        make_question_result("q3", "synthesis", 0.5, 0.6),
        make_question_result("q4", "unanswerable", 0.0, 0.4),
    ]
    summary = summarize(results, ks=(5,))
    assert summary["overall"][5].recall == 0.5      # (1.0 + 0.0 + 0.5) / 3
    assert summary["factual"][5].recall == 0.5
    assert summary["synthesis"][5].recall == 0.5
    assert "unanswerable" not in summary


def test_score_gap_shows_whether_a_threshold_could_separate_the_groups():
    results = [
        make_question_result("q1", "factual", 1.0, 0.75),
        make_question_result("q2", "factual", 1.0, 0.62),
        make_question_result("q3", "unanswerable", 0.0, 0.55),
    ]
    gap = score_gap(results)
    assert gap.lowest_answerable == 0.62
    assert gap.highest_unanswerable == 0.55
    assert gap.separable


def test_score_gap_needs_both_groups():
    assert score_gap([make_question_result("q1", "factual", 1.0, 0.7)]) is None