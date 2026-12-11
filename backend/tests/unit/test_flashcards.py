import pytest

from app.learning.flashcards import MAX_BACK_WORDS, DraftCard, DraftDeck, check_deck, generate_deck
from app.llm.client import LLMResponse
from app.rag.vector_store import Passage

PASSAGES = [
    Passage(text="Mitochondria make ATP.", document_id="bio", document_name="bio.pdf", page_start=11, page_end=11,
            chunk_index=15),
    Passage(text="Ribosomes build proteins.", document_id="bio", document_name="bio.pdf", page_start=12, page_end=12,
            chunk_index=16),
]


def card(**overrides) -> DraftCard:
    fields = {"sources": [1], "front": "What makes most of a cell's ATP?", "back": "The mitochondria."}
    return DraftCard(**(fields | overrides))


def reply(*cards: DraftCard) -> str:
    return DraftDeck(cards=list(cards)).model_dump_json()


class ScriptedLLM:
    def __init__(self, replies):
        self.replies = list(replies)
        self.calls = []

    def complete(self, messages, response_format=None):
        self.calls.append({"messages": messages, "response_format": response_format})
        return LLMResponse(text=self.replies.pop(0), model="fake", prompt_tokens=900, completion_tokens=300,
                           latency_seconds=0.0, cost_usd=None)


def test_a_good_card_is_kept_trimmed_with_its_passages():
    kept, rejected = check_deck(DraftDeck(cards=[card(front=" What makes ATP? ", sources=[2, 1, 2])]), PASSAGES)
    assert rejected == []
    [flashcard] = kept
    assert (flashcard.front, flashcard.back) == ("What makes ATP?", "The mitochondria.")
    assert [(s.number, s.text) for s in flashcard.sources] == [
        (2, "Ribosomes build proteins."), (1, "Mitochondria make ATP."),
    ]


@pytest.mark.parametrize(
    ("overrides", "reason"),
    [
        ({"front": " "}, "empty front"),
        ({"back": ""}, "empty back"),
        ({"back": "word " * (MAX_BACK_WORDS + 1)}, f"back is {MAX_BACK_WORDS + 1} words, over {MAX_BACK_WORDS}"),
        ({"front": "Mitochondria", "back": "mitochondria."}, "back repeats the front"),
        ({"sources": []}, "cites no passage"),
        ({"sources": [3]}, "cites passage 3, which it wasn't given"),
    ],
)
def test_a_flawed_card_is_dropped_with_the_reason(overrides, reason):
    kept, rejected = check_deck(DraftDeck(cards=[card(front="What do ribosomes build?"), card(**overrides)]), PASSAGES)
    assert [c.front for c in kept] == ["What do ribosomes build?"]
    assert rejected == [f"card 2: {reason}"]


def test_a_deck_asks_for_cards_and_tops_up_what_was_dropped():
    llm = ScriptedLLM([
        reply(card(front="What makes ATP?"), card(front="What builds proteins?", back="")),
        reply(card(front="what makes ATP"), card(front="What builds proteins?", back="Ribosomes.", sources=[2])),
    ])
    deck = generate_deck(PASSAGES, llm, count=2)

    assert [c.front for c in deck.cards] == ["What makes ATP?", "What builds proteins?"]
    assert llm.calls[0]["response_format"] is DraftDeck
    first, retry = (call["messages"][-1]["content"] for call in llm.calls)
    assert first.endswith("Write 2 cards.")
    assert "These cards are already written. Don't repeat them:\n- What makes ATP?" in retry
    assert "- empty back" in retry
    assert retry.endswith("Write 1 card.")
    assert deck.rejected == ["attempt 1, card 2: empty back", "attempt 2: repeated an earlier card"]