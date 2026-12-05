from app.llm.client import LLMResponse
from app.rag.answering import NOT_FOUND, answer_question, is_abstention, resolve_citations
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


def retriever_returning(sources):
    return lambda question, k: sources[:k]


def test_valid_citations_resolve_to_pages_and_invalid_ones_are_removed():
    text, citations, invalid = resolve_citations("ATP comes from mitochondria [1][7].", SOURCES)
    assert text == "ATP comes from mitochondria [1]."
    assert [(c.number, c.page_start, c.chunk_index) for c in citations] == [(1, 11, 15)]
    assert invalid == [7]


def test_grouped_and_repeated_citations():
    text, citations, invalid = resolve_citations("Both organelles [1, 2]. Mitochondria again [1].", SOURCES)
    assert text == "Both organelles [1][2]. Mitochondria again [1]."
    assert [c.number for c in citations] == [1, 2]
    assert invalid == []


def test_abstention_detection_ignores_case_and_curly_apostrophes():
    assert is_abstention("I couldn\u2019t find this in your course materials.")
    assert is_abstention("i couldn't find this in your course materials. Sorry!")
    assert not is_abstention("Mitochondria make ATP [1].")


def test_low_relevance_abstains_without_calling_the_llm():
    llm = FakeLLM("should not be used")
    answer = answer_question("Who won the World Cup?", retriever_returning([make_source("x", 0.4, 1, 0)]), llm,
                             k=5, min_score=0.5)
    assert answer.abstained and answer.abstain_reason == "low_relevance"
    assert answer.text == NOT_FOUND
    assert llm.calls == []
    assert answer.llm is None


def test_no_results_counts_as_low_relevance():
    answer = answer_question("Anything?", retriever_returning([]), FakeLLM("unused"), k=5, min_score=0.5)
    assert answer.abstain_reason == "low_relevance"
    assert answer.top_score is None


def test_model_abstention_replaces_the_reply_and_keeps_usage():
    llm = FakeLLM("I couldn't find this in your course materials. But meiosis is cell division.")
    answer = answer_question("What happens in meiosis?", retriever_returning(SOURCES), llm, k=5, min_score=0.5)
    assert answer.abstained and answer.abstain_reason == "not_in_sources"
    assert answer.text == NOT_FOUND
    assert answer.llm.prompt_tokens == 100


def test_grounded_answer_has_verified_citations():
    llm = FakeLLM("Mitochondria make ATP [1].")
    answer = answer_question("What makes ATP?", retriever_returning(SOURCES), llm, k=5, min_score=0.5)
    assert not answer.abstained
    assert answer.text == "Mitochondria make ATP [1]."
    assert [c.page_start for c in answer.citations] == [11]
    assert "Mitochondria make ATP." in llm.calls[0][1]["content"]

def test_wide_brackets_are_normalised_and_resolved():
    text, citations, invalid = resolve_citations("They are called cristae\u30101\u3011\u30102\u3011.", SOURCES)
    assert text == "They are called cristae[1][2]."
    assert [c.number for c in citations] == [1, 2]
    assert invalid == []