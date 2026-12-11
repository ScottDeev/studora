"""Quiz questions: the schema the model fills in, and the checks a question must pass before a student sees it."""
import random

from pydantic import BaseModel, Field

from app.rag.answering import Citation
from app.rag.vector_store import Passage

WRONG_ANSWERS = 3   # plus the correct one: four options per question


class DraftQuestion(BaseModel):
    """One question as the model writes it. Field order matters: it picks its passage before writing about it."""

    sources: list[int] = Field(description="Numbers of the passages this question is based on, e.g. [3]")
    question: str = Field(description="The question, answerable from those passages alone")
    correct_answer: str = Field(description="The correct answer, stated in the passages")
    wrong_answers: list[str] = Field(description="Exactly three answers that are plausible but wrong")
    explanation: str = Field(description="One or two sentences on why the correct answer is right, from the passages")


class DraftQuiz(BaseModel):
    """The model's whole reply."""

    questions: list[DraftQuestion]


class QuizQuestion(BaseModel):
    """A checked question, ready to show: shuffled options, and the passages it came from."""

    question: str
    options: list[str]
    correct_option: int          # index into options
    explanation: str
    sources: list[Citation]


class QuizCheck(BaseModel):
    """The questions that passed, and why each of the others was dropped (logged, and useful for evaluation)."""

    questions: list[QuizQuestion]
    rejected: list[str] = []


def same_text(text: str) -> str:
    """Text compared for repeats: case, spacing and end punctuation don't make two texts different."""
    return " ".join(text.split()).casefold().rstrip(".?!")


def problem(draft: DraftQuestion, passage_count: int) -> str | None:
    """Why this question can't be shown, or None if it can."""
    if not draft.question.strip():
        return "empty question"
    if not draft.explanation.strip():
        return "no explanation"
    if len(draft.wrong_answers) != WRONG_ANSWERS:
        return f"{len(draft.wrong_answers)} wrong answers, not {WRONG_ANSWERS}"
    options = [draft.correct_answer, *draft.wrong_answers]
    if any(not option.strip() for option in options):
        return "an empty option"
    if len({same_text(option) for option in options}) < len(options):
        return "options repeat"
    if not draft.sources:
        return "cites no passage"
    for number in draft.sources:
        if not 1 <= number <= passage_count:
            return f"cites passage {number}, which it wasn't given"
    return None


def check_quiz(draft: DraftQuiz, passages: list[Passage], rng: random.Random | None = None) -> QuizCheck:
    """Keep the questions that pass every check, shuffle their options, and resolve their passage numbers."""
    rng = rng or random.Random()
    kept: list[QuizQuestion] = []
    rejected: list[str] = []
    asked: set[str] = set()
    for index, question in enumerate(draft.questions, start=1):
        reason = problem(question, len(passages))
        if reason is None and same_text(question.question) in asked:
            reason = "repeats an earlier question"
        if reason is not None:
            rejected.append(f"question {index}: {reason}")
            continue
        asked.add(same_text(question.question))

        correct = question.correct_answer.strip()
        options = [correct, *(answer.strip() for answer in question.wrong_answers)]
        rng.shuffle(options)       # models put the right answer first far too often
        numbers = list(dict.fromkeys(question.sources))   # each passage once, in the order cited
        kept.append(
            QuizQuestion(
                question=question.question.strip(),
                options=options,
                correct_option=options.index(correct),
                explanation=question.explanation.strip(),
                sources=[Citation(number=n, **passages[n - 1].model_dump()) for n in numbers],
            )
        )
    return QuizCheck(questions=kept, rejected=rejected)