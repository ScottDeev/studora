import random

import pytest

from app.learning.quiz import DraftQuestion, DraftQuiz, check_quiz
from app.rag.vector_store import Passage

PASSAGES = [
    Passage(text="Mitochondria make ATP.", document_id="bio", document_name="bio.pdf", page_start=11, page_end=11,
            chunk_index=15),
    Passage(text="Ribosomes build proteins.", document_id="bio", document_name="bio.pdf", page_start=12, page_end=13,
            chunk_index=16),
]


def draft(**overrides) -> DraftQuestion:
    fields = {
        "sources": [1],
        "question": "What makes ATP?",
        "correct_answer": "Mitochondria",
        "wrong_answers": ["Ribosomes", "The nucleus", "Lysosomes"],
        "explanation": "Mitochondria make ATP.",
    }
    return DraftQuestion(**(fields | overrides))


def check(*questions: DraftQuestion, seed: int = 0):
    return check_quiz(DraftQuiz(questions=list(questions)), PASSAGES, random.Random(seed))


def test_a_good_question_is_kept_with_its_passage():
    result = check(draft(sources=[2, 1, 2]))
    [question] = result.questions
    assert result.rejected == []
    assert question.options[question.correct_option] == "Mitochondria"
    assert sorted(question.options) == ["Lysosomes", "Mitochondria", "Ribosomes", "The nucleus"]
    assert [(s.number, s.page_start, s.text) for s in question.sources] == [
        (2, 12, "Ribosomes build proteins."), (1, 11, "Mitochondria make ATP."),
    ]


def test_the_correct_answer_is_not_always_in_the_same_place():
    positions = {check(draft(), seed=seed).questions[0].correct_option for seed in range(20)}
    assert len(positions) > 1


@pytest.mark.parametrize(
    ("overrides", "reason"),
    [
        ({"question": "  "}, "empty question"),
        ({"explanation": ""}, "no explanation"),
        ({"wrong_answers": ["Ribosomes", "Lysosomes"]}, "2 wrong answers, not 3"),
        ({"wrong_answers": ["Ribosomes", "", "Lysosomes"]}, "an empty option"),
        ({"wrong_answers": ["Ribosomes", "mitochondria.", "Lysosomes"]}, "options repeat"),
        ({"sources": []}, "cites no passage"),
        ({"sources": [1, 3]}, "cites passage 3, which it wasn't given"),
        ({"sources": [0]}, "cites passage 0, which it wasn't given"),
    ],
)
def test_a_flawed_question_is_dropped_with_the_reason(overrides, reason):
    result = check(draft(question="What builds proteins?"), draft(**overrides))
    assert [q.question for q in result.questions] == ["What builds proteins?"]
    assert result.rejected == [f"question 2: {reason}"]


def test_a_repeated_question_is_dropped():
    result = check(draft(), draft(question="what makes ATP"))
    assert len(result.questions) == 1
    assert result.rejected == ["question 2: repeats an earlier question"]


def test_text_is_trimmed_but_otherwise_kept_as_written():
    [question] = check(draft(question="  What makes ATP?\n", correct_answer=" Mitochondria ")).questions
    assert question.question == "What makes ATP?"
    assert "Mitochondria" in question.options