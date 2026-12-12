import pytest

from app.learning.generation import GenerationError
from app.learning.outline import (
    DraftConcept, DraftOutline, DraftSubtopic, DraftTopic, check_outline, generate_outline, outline_messages,
)
from app.llm.client import LLMResponse
from app.rag.vector_store import Passage


def passage(text: str, name: str, index: int) -> Passage:
    return Passage(text=text, document_id=name, document_name=f"{name}.pdf", page_start=index + 1,
                   page_end=index + 1, chunk_index=index)


PASSAGES = [passage("Mitochondria make ATP.", "ch1", 0), passage("Ribosomes build proteins.", "ch1", 1)]


def subtopic(title="Energy", sources=(1,), concepts=(("ATP", "The cell's energy carrier."),)) -> DraftSubtopic:
    return DraftSubtopic(sources=list(sources), title=title,
                         concepts=[DraftConcept(term=t, meaning=m) for t, m in concepts])


def topic(title="Cell parts", *subtopics: DraftSubtopic) -> DraftTopic:
    return DraftTopic(title=title, subtopics=list(subtopics) or [subtopic()])


def outline(*topics: DraftTopic) -> DraftOutline:
    return DraftOutline(topics=list(topics))


class ScriptedLLM:
    def __init__(self, replies):
        self.replies = list(replies)
        self.calls = []

    def complete(self, messages, response_format=None):
        self.calls.append({"messages": messages, "response_format": response_format})
        return LLMResponse(text=self.replies.pop(0), model="fake", prompt_tokens=900, completion_tokens=300,
                           latency_seconds=0.0, cost_usd=None)


def test_a_good_outline_is_kept_trimmed_with_its_passages():
    draft = outline(topic(" Cell parts ", subtopic(" Energy ", sources=[2, 1, 2], concepts=[(" ATP ", " Energy carrier. ")])))
    [kept], rejected = check_outline(draft, PASSAGES)
    assert rejected == []
    assert kept.title == "Cell parts"
    [sub] = kept.subtopics
    assert (sub.title, [(c.term, c.meaning) for c in sub.concepts]) == ("Energy", [("ATP", "Energy carrier.")])
    assert [s.number for s in sub.sources] == [2, 1]


@pytest.mark.parametrize(
    ("bad", "reason"),
    [
        (subtopic(title=" "), "empty title"),
        (subtopic(concepts=[]), "no key concepts"),
        (subtopic(sources=[]), "cites no passage"),
        (subtopic(sources=[3]), "cites passage 3, which it wasn't given"),
        (subtopic(title="proteins"), "repeats an earlier subtopic"),
    ],
)
def test_a_flawed_subtopic_is_dropped_and_its_topic_kept(bad, reason):
    [kept], rejected = check_outline(outline(topic("Cell parts", subtopic("Proteins"), bad)), PASSAGES)
    assert [s.title for s in kept.subtopics] == ["Proteins"]
    assert rejected == [f"topic 1, subtopic 2: {reason}"]


def test_an_empty_concept_is_dropped_and_its_subtopic_kept():
    draft = outline(topic("Cell parts", subtopic(concepts=[("ATP", "Energy carrier."), ("Ribosome", " ")])))
    [kept], rejected = check_outline(draft, PASSAGES)
    assert [c.term for c in kept.subtopics[0].concepts] == ["ATP"]
    assert rejected == ["topic 1, subtopic 1, concept 2: empty meaning"]


def test_topics_with_no_title_no_usable_subtopics_or_a_repeat_are_dropped():
    draft = outline(topic("Cells"), topic(" "), topic("Genes", subtopic(sources=[])), topic("cells."))
    kept, rejected = check_outline(draft, PASSAGES)
    assert [t.title for t in kept] == ["Cells"]
    assert rejected == [
        "topic 2: empty title",
        "topic 3, subtopic 1: cites no passage",
        "topic 3: no usable subtopics",
        "topic 4: repeats an earlier topic",
    ]


def test_passages_are_given_in_reading_order_with_the_topic():
    later = passage("Genes are made of DNA.", "ch2", 0)
    llm = ScriptedLLM([outline(topic()).model_dump_json()])
    generate_outline([later, PASSAGES[1], PASSAGES[0]], llm, topic="cells")
    content = llm.calls[0]["messages"][-1]["content"]
    assert content.index("Mitochondria") < content.index("Ribosomes") < content.index("Genes")
    assert "Outline only what the passages say about this topic: cells" in content
    assert llm.calls[0]["response_format"] is DraftOutline


def test_a_partly_flawed_outline_is_returned_without_asking_again():
    llm = ScriptedLLM([outline(topic("Cells"), topic("Genes", subtopic(sources=[9]))).model_dump_json()])
    result = generate_outline(PASSAGES, llm)
    assert [t.title for t in result.topics] == ["Cells"]
    assert len(llm.calls) == 1
    assert result.rejected == ["attempt 1, topic 2, subtopic 1: cites passage 9, which it wasn't given",
                               "attempt 1, topic 2: no usable subtopics"]


def test_an_unusable_outline_is_asked_for_again_with_the_reasons():
    llm = ScriptedLLM(["not json", outline(topic()).model_dump_json()])
    result = generate_outline(PASSAGES, llm)
    assert [t.title for t in result.topics] == ["Cell parts"]
    assert "Avoid these mistakes:\n- the reply didn't match the schema" in llm.calls[1]["messages"][-1]["content"]
    assert len(result.llm) == 2


def test_nothing_usable_twice_is_a_generation_error():
    llm = ScriptedLLM([outline().model_dump_json(), outline(topic(" ")).model_dump_json()])
    with pytest.raises(GenerationError):
        generate_outline(PASSAGES, llm)
    assert "- the outline had no topics" in llm.calls[1]["messages"][-1]["content"]


def test_no_passages_is_an_error_without_calling_the_model():
    llm = ScriptedLLM([])
    with pytest.raises(GenerationError):
        generate_outline([], llm)
    assert llm.calls == []
    assert outline_messages(PASSAGES)[-1]["content"].endswith("Write the outline.")