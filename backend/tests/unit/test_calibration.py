from pathlib import Path

import pytest

from app.evaluation.calibration import CalibrationItem, load_calibration, run_calibration
from app.evaluation.judge import JudgeVerdicts, SentenceVerdict
from app.llm.client import LLMResponse

CALIBRATION_FILE = Path(__file__).parents[2] / "evaluation" / "datasets" / "judge_calibration_v0.jsonl"


class FakeJudge:
    def __init__(self, reply: str):
        self.reply = reply

    def complete(self, messages, response_format=None):
        return LLMResponse(text=self.reply, model="fake-judge", prompt_tokens=500, completion_tokens=80,
                           latency_seconds=0.0, cost_usd=None)


def make_item(expected: list[bool]) -> CalibrationItem:
    return CalibrationItem(id="c99", sources=["Mitochondria make ATP."],
                           answer="Mitochondria make ATP [1]. They also photosynthesize [1].", expected=expected)


def test_expected_verdicts_must_match_the_sentence_count():
    with pytest.raises(ValueError, match="2 sentences but 1 expected"):
        make_item([True])


def test_agreement_and_disagreements_are_counted():
    says_all_supported = JudgeVerdicts(verdicts=[
        SentenceVerdict(sentence=1, reason="in source 1", supported=True, citation_correct=True),
        SentenceVerdict(sentence=2, reason="looks fine", supported=True, citation_correct=True),
    ]).model_dump_json()

    result = run_calibration([make_item([True, False])], FakeJudge(says_all_supported))

    assert result.agreement == 0.5
    assert result.sentences == 2
    assert result.disagreements == ["c99 S2: expected unsupported; judge said: looks fine"]


def test_judge_errors_are_recorded():
    result = run_calibration([make_item([True, False])], FakeJudge("not json"))
    assert result.agreement is None
    assert len(result.errors) == 1


def test_calibration_file_is_valid():
    items = load_calibration(CALIBRATION_FILE)
    assert [item.id for item in items] == ["c01", "c02", "c03", "c04", "c05"]
    assert sum(len(item.expected) for item in items) == 12