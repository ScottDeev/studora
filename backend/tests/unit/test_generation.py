import pytest

from app.evaluation.dataset import EvalQuestion
from app.evaluation.generation import GenerationResult, evaluate_answer, summarize_generation
from app.evaluation.judge import FaithfulnessResult, JudgeVerdicts, SentenceVerdict
from app.llm.client import LLMResponse
from app.rag.answering import Answer
from app.rag.vector_store import SearchResult

SOURCES = [
    SearchResult(text="Mitochondria make ATP.", score=0.8, document_id="bio", document_name="bio.pdf",
                 page_start=11, page_end=11, chunk_index=15),
]


def make_question(category: str = "factual") -> EvalQuestion:
    if category == "unanswerable":
        return EvalQuestion(id="q27", question="Who won the World Cup?", category=category,
                            document="bio.pdf", reference_answer="Not covered.", should_abstain=True)
    return EvalQuestion(id="q10", question="What makes ATP?", category=category, document="bio.pdf",
                        evidence=["make ATP"], pages=[11], reference_answer="Mitochondria.")


def llm_response(text: str) -> LLMResponse:
    return LLMResponse(text=text, model="fake", prompt_tokens=2000, completion_tokens=100,
                       reasoning_tokens=10, latency_seconds=1.0, cost_usd=None)


class FakeJudge:
    def __init__(self, reply: str):
        self.reply = reply
        self.calls = 0

    def complete(self, messages, response_format=None):
        self.calls += 1
        self.last_messages = messages
        return LLMResponse(text=self.reply, model="fake-judge", prompt_tokens=500, completion_tokens=80,
                           latency_seconds=0.0, cost_usd=None)


SUPPORTED = JudgeVerdicts(
    verdicts=[SentenceVerdict(sentence=1, reason="r", supported=True, citation_correct=True)]
).model_dump_json()


def test_grounded_answer_is_judged_and_costed():
    answer = Answer(text="Mitochondria make ATP [1].", top_score=0.8, sources=SOURCES,
                    llm=llm_response("Mitochondria make ATP [1]."))
    result = evaluate_answer(make_question(), answer, FakeJudge(SUPPORTED), 0.17, 0.36)
    assert result.outcome == "answered"
    assert result.citation_coverage == 1.0
    assert result.faithfulness.faithfulness == 1.0
    assert result.cost_usd == pytest.approx((2000 * 0.17 + 100 * 0.36) / 1_000_000)


def test_abstention_is_costed_but_not_judged():
    judge = FakeJudge(SUPPORTED)
    text = "I couldn't find this in your course materials."
    answer = Answer(text=text, abstained=True, abstain_reason="low_relevance", top_score=0.44, sources=[],
                    llm=llm_response(text))
    result = evaluate_answer(make_question("unanswerable"), answer, judge, 0.17, 0.36)
    assert result.outcome == "correct_abstention"
    assert result.prompt_tokens == 2000
    assert judge.calls == 0


def test_only_the_part_from_the_sources_is_judged():
    text = "Mitochondria make ATP [1]. The sources don't say how.\n\nFrom general knowledge: through respiration."
    answer = Answer(text=text, general_knowledge=True, top_score=0.8, sources=SOURCES, llm=llm_response(text))
    judge = FakeJudge(SUPPORTED)
    result = evaluate_answer(make_question(), answer, judge, 0.17, 0.36)
    assert result.general_knowledge
    assert result.citation_coverage == 0.5
    assert "general knowledge" not in judge.last_messages[1]["content"]


def test_judge_failure_is_recorded_not_raised():
    answer = Answer(text="Mitochondria make ATP [1].", top_score=0.8, sources=SOURCES,
                    llm=llm_response("Mitochondria make ATP [1]."))
    result = evaluate_answer(make_question(), answer, FakeJudge("not json"), 0.17, 0.36)
    assert result.faithfulness is None
    assert "verdict schema" in result.judge_error


def make_result(category: str, outcome: str, faithfulness: float | None,
                reason: str | None = None, cost: float | None = 0.001) -> GenerationResult:
    judged = None if faithfulness is None else FaithfulnessResult(
        sentences=["s"], verdicts=[], faithfulness=faithfulness, citation_precision=None)
    return GenerationResult(
        id="q", category=category, outcome=outcome, abstain_reason=reason, top_score=0.7, answer="a",
        citation_count=1, invalid_citations=[], citation_coverage=None, faithfulness=judged, judge_error=None,
        prompt_tokens=2000, completion_tokens=100, reasoning_tokens=10, llm_latency_seconds=1.0, cost_usd=cost,
    )


def test_summary_counts_outcomes_and_layers_and_averages_by_category():
    results = [
        make_result("factual", "answered", 1.0),
        make_result("synthesis", "answered", 0.5),
        make_result("unanswerable", "correct_abstention", None, reason="low_relevance", cost=0.0),
    ]
    summary = summarize_generation(results)
    assert summary.outcomes == {"correct_abstention": 1, "missed_abstention": 0,
                                "false_abstention": 0, "answered": 2}
    assert summary.abstention_layers == {"low_relevance": 1}
    assert summary.faithfulness == {"overall": 0.75, "factual": 1.0, "synthesis": 0.5}
    assert summary.total_cost_usd == pytest.approx(0.002)


def test_total_cost_is_unknown_if_any_cost_is_unknown():
    results = [make_result("factual", "answered", 1.0), make_result("factual", "answered", 1.0, cost=None)]
    assert summarize_generation(results).total_cost_usd is None