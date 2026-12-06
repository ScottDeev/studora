import json

import pytest
from pydantic import ValidationError

from app.evaluation.conversations import (
    ConversationCase, RewriteResult, SmallTalkResult, evaluate_rewrite, load_cases, summarize_rewrites,
)
from app.evaluation.dataset import EvalQuestion
from app.llm.client import LLMResponse
from app.rag.chunking import Chunk
from app.rag.vector_store import SearchResult

HISTORY = [{"role": "user", "content": "What do mitochondria do?"}, {"role": "assistant", "content": "Make ATP [1]."}]
TARGET = EvalQuestion(id="q05", question="What are the folds of the inner mitochondrial membrane called?",
                      category="factual", document="bio.pdf", evidence=["folds called cristae"], pages=[11],
                      reference_answer="Cristae.")
CHUNKS = [
    Chunk(text="The inner layer has folds called cristae.", page_start=11, page_end=11, chunk_index=0, token_count=9),
    Chunk(text="Attention is all you need.", page_start=1, page_end=1, chunk_index=1, token_count=6),
]


def keyword_retriever(question, k):
    """Finds the cristae chunk only when the query mentions mitochondria, like a real search would."""
    order = [0, 1] if "mitochondri" in question.lower() else [1, 0]
    return [SearchResult(text=CHUNKS[i].text, score=0.7, document_id="bio", document_name="bio.pdf",
                         page_start=CHUNKS[i].page_start, page_end=CHUNKS[i].page_end, chunk_index=i)
            for i in order][:1]


class FakeRewriter:
    def __init__(self, reply):
        self.reply = reply

    def complete(self, messages):
        return LLMResponse(text=self.reply, model="fake", prompt_tokens=50, completion_tokens=8,
                           latency_seconds=0.0, cost_usd=None)


def case(message="What are its folds called?"):
    return ConversationCase(id="f01", kind="follow_up", history=HISTORY, message=message, target="q05")


def test_small_talk_has_no_target_and_follow_ons_need_history_and_a_target():
    ConversationCase(id="t01", kind="small_talk", message="Hi")
    with pytest.raises(ValidationError):
        ConversationCase(id="t01", kind="small_talk", message="Hi", target="q05")
    with pytest.raises(ValidationError):
        ConversationCase(id="f01", kind="follow_up", message="Why?", target="q05")


def test_targets_must_be_answerable_questions_in_the_dataset(tmp_path):
    path = tmp_path / "cases.jsonl"
    path.write_text(json.dumps(case().model_dump()) + "\n")
    assert load_cases(path, [TARGET])[0].target == "q05"
    with pytest.raises(ValueError, match="f01"):
        load_cases(path, [])


def test_a_good_rewrite_finds_evidence_the_raw_follow_up_misses():
    result = evaluate_rewrite(case(), TARGET, keyword_retriever, CHUNKS, FakeRewriter("What are mitochondria's folds called?"))
    assert result.rewritten
    assert (result.raw_recall, result.rewrite_recall) == (0.0, 1.0)


def test_an_unchanged_message_is_searched_once_and_not_counted_as_rewritten():
    standalone = case(message="What are the folds of mitochondria called?")
    result = evaluate_rewrite(standalone, TARGET, keyword_retriever, CHUNKS,
                              FakeRewriter("what are the folds of mitochondria called"))
    assert not result.rewritten
    assert result.raw_recall == result.rewrite_recall == 1.0


def test_summary_averages_raw_and_rewrite_recall_per_kind():
    def result(kind, rewritten, raw, rewrite):
        return RewriteResult(id="x", kind=kind, message="m", search_query="q", rewritten=rewritten,
                             raw_recall=raw, rewrite_recall=rewrite)

    summary = summarize_rewrites([result("follow_up", True, 0.0, 1.0), result("follow_up", True, 0.5, 1.0),
                                  result("topic_switch", False, 1.0, 1.0)])
    assert (summary["follow_up"].rewritten, summary["follow_up"].raw_recall, summary["follow_up"].rewrite_recall) == \
        (2, 0.25, 1.0)
    assert summary["topic_switch"].rewritten == 0


@pytest.mark.parametrize("abstained, citations, general_knowledge, passed", [
    (False, 0, False, True),
    (True, 0, False, False),
    (False, 1, False, False),
    (False, 0, True, False),
])
def test_small_talk_passes_only_as_a_plain_reply(abstained, citations, general_knowledge, passed):
    result = SmallTalkResult(id="t01", message="Hi", reply="Hello!", abstained=abstained, citations=citations,
                             general_knowledge=general_knowledge)
    assert result.passed is passed