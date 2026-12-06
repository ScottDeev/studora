from app.llm.client import LLMResponse
from app.rag.history import (
    MAX_HISTORY_MESSAGES, REWRITE_PROMPT, build_rewrite_messages, recent_history, search_query_for, strip_citations,
)

HISTORY = [
    {"role": "user", "content": "What do mitochondria do?"},
    {"role": "assistant", "content": "They make ATP [1]. They power muscles [1, 2]."},
]


class FakeRewriter:
    """Returns a fixed rewrite, or raises, and records what it was asked."""

    def __init__(self, reply="Where are mitochondria found?", error=None):
        self.reply = reply
        self.error = error
        self.calls = []

    def complete(self, messages):
        self.calls.append(messages)
        if self.error:
            raise self.error
        return LLMResponse(text=self.reply, model="fake", prompt_tokens=50, completion_tokens=8,
                           latency_seconds=0.0, cost_usd=None)


def test_old_citation_numbers_are_removed():
    assert strip_citations("They make ATP [1]. They power muscles [1, 2]\u30103\u3011.") == \
        "They make ATP. They power muscles."


def test_recent_history_keeps_the_last_messages_without_citations():
    long_history = [{"role": "user", "content": f"q{n}"} for n in range(10)] + HISTORY
    recent = recent_history(long_history)
    assert len(recent) == MAX_HISTORY_MESSAGES
    assert recent[-1] == {"role": "assistant", "content": "They make ATP. They power muscles."}
    assert long_history[-1]["content"].endswith("[1, 2].")          # the stored history isn't changed


def test_rewrite_messages_show_the_conversation_then_the_latest_message():
    system, user = build_rewrite_messages("Where are they found?", HISTORY)
    assert system == {"role": "system", "content": REWRITE_PROMPT}
    assert user["content"] == (
        "<conversation>\nStudent: What do mitochondria do?\nAssistant: They make ATP. They power muscles.\n"
        "</conversation>\n\nLatest message: Where are they found?"
    )


def test_a_first_message_is_searched_as_it_is_without_a_model_call():
    rewriter = FakeRewriter()
    assert search_query_for("What do mitochondria do?", [], rewriter) == "What do mitochondria do?"
    assert rewriter.calls == []


def test_a_follow_up_is_searched_as_its_standalone_rewrite():
    assert search_query_for("Where are they found?", HISTORY, FakeRewriter("  Where are mitochondria found?\n")) == \
        "Where are mitochondria found?"


def test_a_failed_or_odd_rewrite_falls_back_to_the_original_message():
    assert search_query_for("Where?", HISTORY, FakeRewriter(error=RuntimeError("rate limited"))) == "Where?"
    assert search_query_for("Where?", HISTORY, FakeRewriter("")) == "Where?"
    assert search_query_for("Where?", HISTORY, FakeRewriter("x" * 501)) == "Where?"