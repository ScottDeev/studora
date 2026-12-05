import json

import pytest
from pydantic import ValidationError

from app.evaluation.dataset import EvalQuestion, load_dataset

ANSWERABLE = {
    "id": "q1",
    "question": "What does the Golgi apparatus do?",
    "category": "factual",
    "document": "bio.pdf",
    "evidence": ["The Golgi apparatus sorts proteins."],
    "pages": [17],
    "reference_answer": "It sorts and packages proteins.",
}
UNANSWERABLE = {
    "id": "q2",
    "question": "Who won the 2018 World Cup?",
    "category": "unanswerable",
    "document": "bio.pdf",
    "reference_answer": "The document does not cover this.",
    "should_abstain": True,
}


def write_jsonl(path, records) -> None:
    path.write_text("\n".join(json.dumps(record) for record in records) + "\n\n", encoding="utf-8")


def test_loads_questions_and_skips_blank_lines(tmp_path):
    path = tmp_path / "dataset.jsonl"
    write_jsonl(path, [ANSWERABLE, UNANSWERABLE])

    questions = load_dataset(path)

    assert [question.id for question in questions] == ["q1", "q2"]
    assert questions[1].evidence == []


def test_answerable_question_without_evidence_is_rejected():
    with pytest.raises(ValidationError, match="need evidence"):
        EvalQuestion(**(ANSWERABLE | {"evidence": []}))


def test_unanswerable_question_with_evidence_is_rejected():
    with pytest.raises(ValidationError, match="need evidence"):
        EvalQuestion(**(UNANSWERABLE | {"evidence": ["some text"]}))


def test_unknown_category_is_rejected():
    with pytest.raises(ValidationError):
        EvalQuestion(**(ANSWERABLE | {"category": "trivia"}))


def test_duplicate_ids_are_rejected(tmp_path):
    path = tmp_path / "dataset.jsonl"
    write_jsonl(path, [ANSWERABLE, ANSWERABLE])

    with pytest.raises(ValueError, match="Duplicate question ids"):
        load_dataset(path)