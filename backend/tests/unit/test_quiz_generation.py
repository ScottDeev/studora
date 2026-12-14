import litellm
import pytest

from app.learning.generation import ATTEMPTS, GenerationError, build_messages
from app.learning.quiz import QUIZ, DraftQuestion, DraftQuiz, generate_quiz
from app.llm.client import LLMResponse
from app.rag.vector_store import Passage

PASSAGES = [
    Passage(text="Mitochondria make ATP.", document_id="bio", document_name="bio.pdf", page_start=11, page_end=11,
            chunk_index=15),
    Passage(text="Ribosomes build proteins.", document_id="bio", document_name="bio.pdf", page_start=12, page_end=12,
            chunk_index=16),
]


def question(text: str, **overrides) -> DraftQuestion:
    fields = {"sources": [1], "question": text, "correct_answer": "Right",
              "wrong_answers": ["Wrong 1", "Wrong 2", "Wrong 3"], "explanation": "Because the passage says so."}
    return DraftQuestion(**(fields | overrides))


def reply(*questions: DraftQuestion) -> str:
    return DraftQuiz(questions=list(questions)).model_dump_json()


def json_rejected() -> litellm.BadRequestError:
    # What LiteLLM raises today: Groq's message only; the error code isn't in it.
    return litellm.BadRequestError(message="GroqException - Failed to validate JSON. Please adjust your prompt.",
                                   model="groq/quiz", llm_provider="groq")


class ScriptedLLM:
    """Returns the given replies in order (raising any that are errors) and records every call."""

    def __init__(self, replies):
        self.replies = list(replies)
        self.calls = []

    def complete(self, messages, response_format=None):
        self.calls.append({"messages": messages, "response_format": response_format})
        item = self.replies.pop(0)
        if isinstance(item, Exception):
            raise item
        return LLMResponse(text=item, model="fake", prompt_tokens=900, completion_tokens=400,
                           latency_seconds=0.0, cost_usd=None)


def user_message(call) -> str:
    return call["messages"][-1]["content"]


def test_the_request_numbers_the_passages_and_says_how_many_and_on_what():
    messages = build_messages(QUIZ, PASSAGES, 3, topic="cell energy")
    assert "Spread the questions across the passages" in messages[0]["content"]
    user = messages[1]["content"]
    assert "[1] bio.pdf, p. 11\nMitochondria make ATP." in user
    assert "[2] bio.pdf, p. 12" in user
    assert "Focus on this topic: cell energy" in user
    assert user.endswith("Write 3 questions.")


def test_one_good_reply_is_one_call():
    llm = ScriptedLLM([reply(question("What makes ATP?"), question("What builds proteins?", sources=[2]))])
    quiz = generate_quiz(PASSAGES, llm, count=2)
    assert [q.question for q in quiz.questions] == ["What makes ATP?", "What builds proteins?"]
    assert quiz.rejected == []
    assert len(quiz.llm) == 1
    assert llm.calls[0]["response_format"] is DraftQuiz


def test_dropped_questions_are_topped_up_once_with_what_to_avoid():
    llm = ScriptedLLM([
        reply(question("What makes ATP?"), question("What builds proteins?", sources=[7])),
        reply(question("What builds proteins?", sources=[2])),
    ])
    quiz = generate_quiz(PASSAGES, llm, count=2)

    assert [q.question for q in quiz.questions] == ["What makes ATP?", "What builds proteins?"]
    assert quiz.rejected == ["attempt 1, question 2: cites passage 7, which it wasn't given"]
    retry = user_message(llm.calls[1])
    assert "- What makes ATP?" in retry                       # don't repeat what's kept
    assert "- cites passage 7, which it wasn't given" in retry
    assert retry.endswith("Write 1 question.")                # only what's missing


def test_a_reply_rejected_as_invalid_json_is_asked_again():
    llm = ScriptedLLM([json_rejected(), reply(question("What makes ATP?"))])
    quiz = generate_quiz(PASSAGES, llm, count=1)
    assert len(quiz.questions) == 1
    assert quiz.rejected == ["attempt 1: the reply wasn't valid JSON"]


def test_a_reply_that_isnt_a_quiz_is_asked_again():
    llm = ScriptedLLM(['{"questions": "none"}', reply(question("What makes ATP?"))])
    assert len(generate_quiz(PASSAGES, llm, count=1).questions) == 1


def test_a_repeat_across_attempts_is_dropped():
    llm = ScriptedLLM([
        reply(question("What makes ATP?"), question("", sources=[1])),
        reply(question("what makes ATP")),
    ])
    quiz = generate_quiz(PASSAGES, llm, count=2)
    assert [q.question for q in quiz.questions] == ["What makes ATP?"]
    assert "attempt 2: repeated an earlier question" in quiz.rejected


def test_extra_questions_are_trimmed_to_the_count():
    llm = ScriptedLLM([reply(question("Q1?"), question("Q2?"), question("Q3?"))])
    assert [q.question for q in generate_quiz(PASSAGES, llm, count=2).questions] == ["Q1?", "Q2?"]


def test_no_usable_questions_is_a_quiz_error_after_every_attempt():
    llm = ScriptedLLM([json_rejected()] * ATTEMPTS)
    with pytest.raises(GenerationError):
        generate_quiz(PASSAGES, llm, count=3)
    assert len(llm.calls) == ATTEMPTS


def test_other_provider_errors_are_not_swallowed():
    llm = ScriptedLLM([litellm.BadRequestError(message="context too long", model="groq/quiz", llm_provider="groq")])
    with pytest.raises(litellm.BadRequestError):
        generate_quiz(PASSAGES, llm, count=1)


def test_no_passages_is_a_quiz_error_without_calling_the_model():
    llm = ScriptedLLM([])
    with pytest.raises(GenerationError):
        generate_quiz([], llm, count=1)
    assert llm.calls == []