import litellm
import pytest

from app.evaluation.judge import (
    JUDGE_PROMPT,
    JudgeError,
    JudgeVerdicts,
    SentenceVerdict,
    build_judge_messages,
    judge_faithfulness,
    score_verdicts,
)
from app.llm.client import LLMResponse
from app.rag.vector_store import SearchResult


def make_source(text: str, page: int) -> SearchResult:
    return SearchResult(
        text=text, score=0.8, document_id="bio", document_name="bio.pdf",
        page_start=page, page_end=page, chunk_index=page,
    )


SOURCES = [make_source("Mitochondria make ATP.", 11), make_source("Chloroplasts capture light.", 13)]


def verdict(number: int, supported: bool, citation_correct: bool | None = None) -> SentenceVerdict:
    return SentenceVerdict(sentence=number, reason="r", supported=supported, citation_correct=citation_correct)


class FakeJudge:
    """Returns a fixed reply and records which response_format it was asked for."""

    def __init__(self, reply: str):
        self.reply = reply
        self.formats = []

    def complete(self, messages, response_format=None):
        self.formats.append(response_format)
        return LLMResponse(
            text=self.reply, model="fake-judge", prompt_tokens=500, completion_tokens=80,
            latency_seconds=0.0, cost_usd=None,
        )


def test_judge_messages_label_sentences_apart_from_sources():
    system, user = build_judge_messages(["Mitochondria make ATP [1]."], SOURCES)
    assert system["content"] == JUDGE_PROMPT
    assert "[S1] Mitochondria make ATP [1]." in user["content"]
    assert "[1] bio.pdf, p. 11" in user["content"]


def test_scores_faithfulness_and_citation_precision():
    sentences = ["Mitochondria make ATP [1].", "They also store calcium [2].", "Cells are alive."]
    result = score_verdicts(sentences, [verdict(1, True, True), verdict(2, False, False), verdict(3, False, True)])
    assert result.faithfulness == pytest.approx(1 / 3)
    assert result.citation_precision == 0.5            # only sentences 1 and 2 cite anything
    assert result.verdicts[2].citation_correct is None  # the judge's value is dropped: sentence 3 cites nothing


def test_missing_verdict_is_an_error():
    with pytest.raises(JudgeError):
        score_verdicts(["A [1].", "B."], [verdict(1, True, True)])


def test_judge_faithfulness_requests_the_schema_and_parses_the_reply():
    judge = FakeJudge(JudgeVerdicts(verdicts=[verdict(1, True, True)]).model_dump_json())
    result = judge_faithfulness("Mitochondria make ATP [1].", SOURCES, judge)
    assert judge.formats == [JudgeVerdicts]
    assert result.faithfulness == 1.0
    assert result.judge.model == "fake-judge"


def test_invalid_judge_reply_is_an_error():
    judge = FakeJudge("not json")
    with pytest.raises(JudgeError):
        judge_faithfulness("Mitochondria make ATP [1].", SOURCES, judge)
    assert len(judge.formats) == 2

def test_empty_answer_is_not_judged():
    judge = FakeJudge("unused")
    assert judge_faithfulness("", SOURCES, judge) is None
    assert judge.formats == []

class ScriptedJudge:
    """Returns the given replies in order (raising any that are errors) and records the messages of every call."""

    def __init__(self, replies: list[str]):
        self.replies = list(replies)
        self.calls = []


    def complete(self, messages, response_format=None):
        self.calls.append(messages)
        reply = self.replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return LLMResponse(text=reply, model="fake-judge", prompt_tokens=500,
                           completion_tokens=80, latency_seconds=0.0, cost_usd=None)


def test_malformed_reply_is_retried_with_a_correction():
    too_few = JudgeVerdicts(verdicts=[verdict(1, True, True)]).model_dump_json()
    complete = JudgeVerdicts(verdicts=[verdict(1, True, True), verdict(2, False, None)]).model_dump_json()
    judge = ScriptedJudge([too_few, complete])

    result = judge_faithfulness("Mitochondria make ATP [1]. They photosynthesize.", SOURCES, judge)

    assert result.faithfulness == 0.5
    assert len(judge.calls) == 2
    retry = judge.calls[1]
    assert retry[2] == {"role": "assistant", "content": too_few}
    assert "S1-S2" in retry[3]["content"]

def json_rejected() -> litellm.BadRequestError:
    # What LiteLLM raises today: Groq's message only; the error code isn't in it.
    return litellm.BadRequestError(message="GroqException - Failed to validate JSON. Please adjust your prompt.",
                                   model="groq/judge", llm_provider="groq")


def test_a_reply_the_provider_rejects_as_invalid_json_is_asked_again():
    valid = JudgeVerdicts(verdicts=[verdict(1, True, True)]).model_dump_json()
    judge = ScriptedJudge([json_rejected(), valid])

    result = judge_faithfulness("Mitochondria make ATP [1].", SOURCES, judge)

    assert result.faithfulness == 1.0
    assert judge.calls[0] == judge.calls[1]          # nothing to correct, so the same request again


def test_repeated_json_rejections_become_a_judge_error_not_a_crash():
    judge = ScriptedJudge([json_rejected(), json_rejected()])
    with pytest.raises(JudgeError, match="invalid JSON"):
        judge_faithfulness("Mitochondria make ATP [1].", SOURCES, judge)


def test_other_bad_requests_still_stop_the_run():
    wrong_model = litellm.BadRequestError(message="model not found", model="groq/judge", llm_provider="groq")
    with pytest.raises(litellm.BadRequestError):
        judge_faithfulness("Mitochondria make ATP [1].", SOURCES, ScriptedJudge([wrong_model]))