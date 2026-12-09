import asyncio

from app.rag.answering import (
    NOT_FOUND, answer_question, check_citations, is_abstention, split_general_knowledge, stream_answer,
)
from app.rag.vector_store import SearchResult
from app.llm.client import LLMResponse
from app.rag.answering import NOT_FOUND, answer_question, is_abstention
from app.rag.vector_store import SearchResult


def make_source(text: str, score: float, page: int, index: int) -> SearchResult:
    return SearchResult(
        text=text, score=score, document_id="bio", document_name="bio.pdf",
        page_start=page, page_end=page, chunk_index=index,
    )


SOURCES = [
    make_source("Mitochondria make ATP.", 0.8, 11, 15),
    make_source("Chloroplasts capture light.", 0.7, 13, 18),
]


class FakeLLM:
    """Returns a fixed reply and records the messages it was sent."""

    def __init__(self, reply: str):
        self.reply = reply
        self.calls = []

    def complete(self, messages):
        self.calls.append(messages)
        return LLMResponse(
            text=self.reply, model="fake", prompt_tokens=100, completion_tokens=10,
            latency_seconds=0.0, cost_usd=None,
        )
    async def stream(self, messages):
        """The same reply, three characters at a time, then the full response, like LLMClient.stream."""
        for start in range(0, len(self.reply), 3):
            yield self.reply[start:start + 3]
        yield self.complete(messages)


def retriever_returning(sources):
    return lambda question, k: sources[:k]



def test_abstention_detection_ignores_case_and_curly_apostrophes():
    assert is_abstention("I couldn\u2019t find this in your course materials.")
    assert is_abstention("i couldn't find this in your course materials. Sorry!")
    assert not is_abstention("Mitochondria make ATP [1].")


def test_weak_sources_are_withheld_and_the_model_replies_without_them():
    llm = FakeLLM("Hello! Ask me anything about your course materials.")
    answer = answer_question("Hi", retriever_returning([make_source("x", 0.4, 1, 0)]), llm, k=5, min_score=0.5)
    assert "<sources>\nNo relevant passages" in llm.calls[0][1]["content"]
    assert answer.sources == []
    assert answer.top_score == 0.4
    assert not answer.abstained
    assert answer.text == llm.reply


def test_abstaining_without_sources_is_low_relevance():
    answer = answer_question("Anything?", retriever_returning([]), FakeLLM(NOT_FOUND), k=5, min_score=0.5)
    assert answer.abstained and answer.abstain_reason == "low_relevance"
    assert answer.top_score is None


def test_citations_without_sources_are_all_invalid():
    answer = answer_question("Hi", retriever_returning([]), FakeLLM("Hello [1]."), k=5, min_score=0.5)
    assert answer.citations == []
    assert answer.invalid_citations == [1]


def test_labelled_general_knowledge_is_flagged_and_split_off():
    reply = f"{NOT_FOUND}\n\nfrom general knowledge: meiosis halves the chromosome number."
    answer = answer_question("What happens in meiosis?", retriever_returning(SOURCES), FakeLLM(reply), k=5, min_score=0.5)
    assert answer.abstained and answer.general_knowledge
    assert answer.text == reply
    assert split_general_knowledge(reply) == (NOT_FOUND, "from general knowledge: meiosis halves the chromosome number.")
    assert split_general_knowledge("Mitochondria make ATP [1].") == ("Mitochondria make ATP [1].", "")


def test_model_abstention_is_flagged_and_its_reply_kept_as_written():
    llm = FakeLLM("I couldn't find this in your course materials. But meiosis is cell division.")
    answer = answer_question("What happens in meiosis?", retriever_returning(SOURCES), llm, k=5, min_score=0.5)
    assert answer.abstained and answer.abstain_reason == "not_in_sources"
    assert answer.text == llm.reply
    assert answer.llm.prompt_tokens == 100


def test_grounded_answer_has_verified_citations():
    llm = FakeLLM("Mitochondria make ATP [1].")
    answer = answer_question("What makes ATP?", retriever_returning(SOURCES), llm, k=5, min_score=0.5)
    assert not answer.abstained
    assert answer.text == "Mitochondria make ATP [1]."
    assert [c.page_start for c in answer.citations] == [11]
    assert "Mitochondria make ATP." in llm.calls[0][1]["content"]

def test_citations_resolve_to_pages_and_unknown_numbers_are_reported():
    citations, invalid = check_citations("ATP comes from mitochondria [1][7].", SOURCES)
    assert [(c.number, c.page_start, c.chunk_index, c.text) for c in citations] == [
        (1, 11, 15, "Mitochondria make ATP."),
    ]
    assert invalid == [7]


def test_the_reply_is_never_rewritten():
    llm = FakeLLM("Mitochondria make ATP [1][7].")
    answer = answer_question("What makes ATP?", retriever_returning(SOURCES), llm, k=5, min_score=0.5)
    assert answer.text == "Mitochondria make ATP [1][7]."
    assert [c.number for c in answer.citations] == [1]
    assert answer.invalid_citations == [7]


def collect(stream):
    """Run an async generator to the end and return everything it yielded."""
    async def gather():
        return [part async for part in stream]

    return asyncio.run(gather())


def test_stream_sends_the_reply_exactly_as_written_then_the_annotated_answer():
    llm = FakeLLM("Mitochondria make ATP [1][7].")
    *pieces, answer = collect(stream_answer("What makes ATP?", retriever_returning(SOURCES), llm, k=5, min_score=0.5))
    assert "".join(pieces) == llm.reply
    assert answer.text == llm.reply
    assert [c.number for c in answer.citations] == [1]
    assert answer.invalid_citations == [7]


def test_stream_replies_without_weak_sources():
    llm = FakeLLM("Hello! Ask me about your course materials.")
    *pieces, answer = collect(stream_answer("Hi", retriever_returning([make_source("x", 0.4, 1, 0)]), llm,
                                            k=5, min_score=0.5))
    assert "".join(pieces) == llm.reply
    assert answer.sources == []
    assert not answer.abstained

class FakeRewriter:
    """Always rewrites to the same standalone question."""

    def __init__(self, reply):
        self.reply = reply

    def complete(self, messages):
        return LLMResponse(text=self.reply, model="fake", prompt_tokens=50, completion_tokens=8,
                           latency_seconds=0.0, cost_usd=None)


def recording_retriever(sources, searched):
    def retrieve(question, k):
        searched.append(question)
        return sources[:k]
    return retrieve


HISTORY = [
    {"role": "user", "content": "What do mitochondria do?"},
    {"role": "assistant", "content": "They make ATP [1]."},
]


def test_a_follow_up_searches_with_the_rewrite_but_the_model_sees_the_real_message_and_history():
    searched, llm = [], FakeLLM("In muscle cells [1].")
    answer = answer_question("Where are they?", recording_retriever(SOURCES, searched), llm, k=5, min_score=0.5,
                             history=HISTORY, rewriter=FakeRewriter("Where are mitochondria?"))
    assert searched == ["Where are mitochondria?"]
    assert answer.search_query == "Where are mitochondria?"
    sent = llm.calls[0]
    assert sent[1:3] == [HISTORY[0], {"role": "assistant", "content": "They make ATP."}]
    assert sent[-1]["content"].endswith("Student: Where are they?")


def test_stream_uses_the_rewrite_for_search_too():
    searched = []
    *_, answer = collect(stream_answer("Where are they?", recording_retriever(SOURCES, searched), FakeLLM("Muscle [1]."),
                                       k=5, min_score=0.5, history=HISTORY, rewriter=FakeRewriter("Where are mitochondria?")))
    assert searched == ["Where are mitochondria?"]
    assert answer.search_query == "Where are mitochondria?"