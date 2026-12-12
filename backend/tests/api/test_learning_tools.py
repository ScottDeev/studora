import litellm
import pytest
from fastapi.testclient import TestClient

from app.api.dependencies import (
    get_course_repository,
    get_document_repository,
    get_document_search,
    get_learning_llm,
    get_outline_repository,
    get_vector_store,
)
from app.core.config import get_settings
from app.learning.quiz import DraftQuestion, DraftQuiz
from app.learning.flashcards import DraftCard, DraftDeck
from app.learning.outline import DraftConcept, DraftOutline, DraftSubtopic, DraftTopic
from app.llm.client import LLMResponse
from app.main import create_app
from app.rag.vector_store import Passage, SearchResult
from app.repositories.courses import InMemoryCourseRepository
from app.repositories.documents import InMemoryDocumentRepository, new_document
from app.repositories.outlines import InMemoryOutlineRepository

ALICE = {"Authorization": "Bearer dev:alice"}
BOB = {"Authorization": "Bearer dev:bob"}

PASSAGE = Passage(text="Mitochondria make ATP.", document_id="bio", document_name="bio.pdf", page_start=11,
                  page_end=11, chunk_index=15)


class FakeStore:
    def __init__(self, passages):
        self.items = passages
        self.asked = []

    def passages(self, owner_id, course_id, document_ids=None):
        self.asked.append((owner_id, course_id))
        return self.items


class FakeSearch:
    def __init__(self, results):
        self.results = results
        self.queries = []

    def retriever(self, owner_id, course_id=None):
        def retrieve(query, k):
            self.queries.append((owner_id, course_id, query))
            return self.results[:k]

        return retrieve


class FakeLLM:
    """Replies with the given quiz JSON, or raises the given error; records what it was sent."""

    def __init__(self, reply=None, error=None):
        self.reply = reply
        self.error = error
        self.calls = []

    def complete(self, messages, response_format=None):
        self.calls.append(messages)
        if self.error:
            raise self.error
        return LLMResponse(text=self.reply, model="fake", prompt_tokens=900, completion_tokens=400,
                           latency_seconds=0.0, cost_usd=None)


def quiz_reply(*questions: str, sources=(1,)) -> str:
    return DraftQuiz(questions=[
        DraftQuestion(sources=list(sources), question=text, correct_answer="Mitochondria",
                      wrong_answers=["Ribosomes", "The nucleus", "Lysosomes"], explanation="Mitochondria make ATP.")
        for text in questions
    ]).model_dump_json()


@pytest.fixture
def courses():
    repository = InMemoryCourseRepository()
    repository.create("alice", "Biology")
    return repository


def client_with(courses, store=None, search=None, llm=None, outlines=None, documents=None):
    app = create_app()
    app.dependency_overrides[get_outline_repository] = lambda: outlines if outlines is not None else InMemoryOutlineRepository()
    app.dependency_overrides[get_document_repository] = lambda: documents or InMemoryDocumentRepository()
    app.dependency_overrides[get_course_repository] = lambda: courses
    app.dependency_overrides[get_vector_store] = lambda: store or FakeStore([PASSAGE])
    app.dependency_overrides[get_document_search] = lambda: search or FakeSearch([])
    app.dependency_overrides[get_learning_llm] = lambda: llm or FakeLLM(quiz_reply("What makes ATP?"))
    return TestClient(app)


def course_id(courses) -> str:
    return courses.for_owner("alice")[0].id


def test_a_quiz_covers_the_course_and_cites_its_passages(courses):
    store = FakeStore([PASSAGE])
    llm = FakeLLM(quiz_reply("What makes ATP?", "Which organelle makes ATP?"))
    response = client_with(courses, store=store, llm=llm).post(
        "/api/v1/learning-tools/quiz", json={"courseId": course_id(courses), "count": 2}, headers=ALICE)

    assert response.status_code == 200
    body = response.json()
    assert body["topic"] is None
    first = body["questions"][0]
    assert first["question"] == "What makes ATP?"
    assert first["options"][first["correctOption"]] == "Mitochondria"
    assert first["sources"] == [{"number": 1, "documentId": "bio", "documentName": "bio.pdf", "pageStart": 11,
                                 "pageEnd": 11, "text": "Mitochondria make ATP."}]
    assert len(body["questions"]) == 2
    assert store.asked == [("alice", course_id(courses))]
    assert "Mitochondria make ATP." in llm.calls[0][-1]["content"]


def test_a_topic_quiz_uses_the_passages_that_match_it(courses):
    search = FakeSearch([SearchResult(**PASSAGE.model_dump(), score=0.8)])
    llm = FakeLLM(quiz_reply("What makes ATP?"))
    response = client_with(courses, search=search, llm=llm).post(
        "/api/v1/learning-tools/quiz", json={"courseId": course_id(courses), "topic": " cell energy ", "count": 1},
        headers=ALICE)

    assert response.status_code == 200
    assert response.json()["topic"] == "cell energy"
    assert search.queries == [("alice", course_id(courses), "cell energy")]
    assert "Focus on this topic: cell energy" in llm.calls[0][-1]["content"]


def test_a_topic_nothing_matches_is_explained_without_calling_the_model(courses):
    llm = FakeLLM()
    search = FakeSearch([SearchResult(**PASSAGE.model_dump(), score=0.1)])
    response = client_with(courses, search=search, llm=llm).post(
        "/api/v1/learning-tools/quiz", json={"courseId": course_id(courses), "topic": "football"}, headers=ALICE)
    assert response.status_code == 422
    assert "matches that topic" in response.json()["detail"]
    assert llm.calls == []


def test_a_course_without_ready_documents_is_explained(courses):
    response = client_with(courses, store=FakeStore([])).post(
        "/api/v1/learning-tools/quiz", json={"courseId": course_id(courses)}, headers=ALICE)
    assert response.status_code == 422
    assert response.json()["detail"] == "This course has no ready documents yet. Add a PDF first."



@pytest.mark.parametrize("count", [0, 11])
def test_the_number_of_questions_is_limited(courses, count):
    response = client_with(courses).post(
        "/api/v1/learning-tools/quiz", json={"courseId": course_id(courses), "count": count}, headers=ALICE)
    assert response.status_code == 422


def test_questions_that_never_pass_the_checks_are_a_502_with_a_plain_reason(courses):
    llm = FakeLLM(quiz_reply("What makes ATP?", sources=(9,)))      # cites a passage it wasn't given, every time
    response = client_with(courses, llm=llm).post(
        "/api/v1/learning-tools/quiz", json={"courseId": course_id(courses)}, headers=ALICE)
    assert response.status_code == 502
    assert response.json()["detail"] == "The model's questions didn't pass the checks. Try again."


def test_a_rate_limited_model_is_a_429(courses):
    llm = FakeLLM(error=litellm.RateLimitError(message="slow down", model="groq/x", llm_provider="groq"))
    response = client_with(courses, llm=llm).post(
        "/api/v1/learning-tools/quiz", json={"courseId": course_id(courses)}, headers=ALICE)
    assert response.status_code == 429

def deck_reply(*fronts: str) -> str:
    return DraftDeck(cards=[DraftCard(sources=[1], front=front, back="Mitochondria.") for front in fronts]).model_dump_json()


def test_flashcards_cover_the_course_and_cite_their_passages(courses):
    llm = FakeLLM(deck_reply("What makes ATP?", "Where does cellular respiration happen?"))
    response = client_with(courses, llm=llm).post(
        "/api/v1/learning-tools/flashcards", json={"courseId": course_id(courses), "count": 2}, headers=ALICE)

    assert response.status_code == 200
    body = response.json()
    assert body["topic"] is None
    assert [card["front"] for card in body["cards"]] == ["What makes ATP?", "Where does cellular respiration happen?"]
    assert body["cards"][0]["back"] == "Mitochondria."
    assert body["cards"][0]["sources"][0]["text"] == "Mitochondria make ATP."
    assert llm.calls[0][-1]["content"].endswith("Write 2 cards.")


def test_a_deck_is_ten_cards_unless_asked_and_at_most_twenty(courses):
    llm = FakeLLM(deck_reply("What makes ATP?"))
    client = client_with(courses, llm=llm)
    client.post("/api/v1/learning-tools/flashcards", json={"courseId": course_id(courses)}, headers=ALICE)
    assert llm.calls[0][-1]["content"].endswith("Write 10 cards.")
    too_many = client.post("/api/v1/learning-tools/flashcards", json={"courseId": course_id(courses), "count": 21},
                           headers=ALICE)
    assert too_many.status_code == 422


@pytest.mark.parametrize("tool", ["quiz", "flashcards", "outline"])
def test_every_tool_refuses_another_users_course_before_reading_anything(courses, tool):
    store, llm = FakeStore([PASSAGE]), FakeLLM()
    response = client_with(courses, store=store, llm=llm).post(
        f"/api/v1/learning-tools/{tool}", json={"courseId": course_id(courses)}, headers=BOB)
    assert response.status_code == 404
    assert store.asked == [] and llm.calls == []


def test_flashcards_that_never_pass_the_checks_are_a_502(courses):
    llm = FakeLLM(DraftDeck(cards=[DraftCard(sources=[9], front="What makes ATP?", back="Mitochondria.")]).model_dump_json())
    response = client_with(courses, llm=llm).post(
        "/api/v1/learning-tools/flashcards", json={"courseId": course_id(courses)}, headers=ALICE)
    assert response.status_code == 502
    assert response.json()["detail"] == "The model's cards didn't pass the checks. Try again."

def outline_reply(sources=(1,)) -> str:
    return DraftOutline(topics=[DraftTopic(title="Cell energy", subtopics=[
        DraftSubtopic(sources=list(sources), title="Mitochondria",
                      concepts=[DraftConcept(term="ATP", meaning="Made by mitochondria.")]),
    ])]).model_dump_json()


def test_an_outline_covers_the_course_with_cited_subtopics(courses):
    llm = FakeLLM(outline_reply())
    response = client_with(courses, llm=llm).post(
        "/api/v1/learning-tools/outline", json={"courseId": course_id(courses)}, headers=ALICE)

    assert response.status_code == 200
    body = response.json()
    saved = {key: body.pop(key) for key in ("id", "createdAt", "documentIds")}
    assert saved["id"] and saved["createdAt"] and saved["documentIds"] == []
    assert body == {"topic": None, "topics": [{"title": "Cell energy", "subtopics": [{
        "title": "Mitochondria",
        "concepts": [{"term": "ATP", "meaning": "Made by mitochondria."}],
        "sources": [{"number": 1, "documentId": "bio", "documentName": "bio.pdf", "pageStart": 11, "pageEnd": 11,
                     "text": "Mitochondria make ATP."}],
    }]}]}
    assert llm.calls[0][-1]["content"].endswith("Write the outline.")


def test_a_topic_outline_uses_the_passages_that_match_it(courses):
    search = FakeSearch([SearchResult(**PASSAGE.model_dump(), score=0.8)])
    llm = FakeLLM(outline_reply())
    response = client_with(courses, search=search, llm=llm).post(
        "/api/v1/learning-tools/outline", json={"courseId": course_id(courses), "topic": "cell energy"}, headers=ALICE)
    assert response.status_code == 200
    assert response.json()["topic"] == "cell energy"
    assert "Outline only what the passages say about this topic: cell energy" in llm.calls[0][-1]["content"]


def test_an_outline_that_never_passes_the_checks_is_a_502(courses):
    response = client_with(courses, llm=FakeLLM(outline_reply(sources=(9,)))).post(
        "/api/v1/learning-tools/outline", json={"courseId": course_id(courses)}, headers=ALICE)
    assert response.status_code == 502
    assert response.json()["detail"] == "The model's outline didn't pass the checks. Try again."

def test_an_outline_is_saved_with_the_ready_documents_and_listed_for_its_course(courses):
    outlines, documents = InMemoryOutlineRepository(), InMemoryDocumentRepository()
    ready = documents.add(new_document("alice", course_id(courses), "d1", "cells.pdf", 4))
    documents.update(ready.model_copy(update={"processing_status": "completed"}))
    documents.add(new_document("alice", course_id(courses), "d2", "genes.pdf", 4))          # still processing
    client = client_with(courses, llm=FakeLLM(outline_reply()), outlines=outlines, documents=documents)

    made = client.post("/api/v1/learning-tools/outline", json={"courseId": course_id(courses)}, headers=ALICE).json()
    assert made["documentIds"] == ["d1"]

    listed = client.get("/api/v1/learning-tools/outlines", params={"courseId": course_id(courses)}, headers=ALICE)
    assert listed.status_code == 200
    assert listed.json() == [made]


def test_making_an_outline_again_replaces_the_saved_one_for_that_topic(courses):
    search = FakeSearch([SearchResult(**PASSAGE.model_dump(), score=0.8)])
    client = client_with(courses, search=search, llm=FakeLLM(outline_reply()), outlines=InMemoryOutlineRepository())
    for topic in (None, "Cells", " cells "):
        made = client.post("/api/v1/learning-tools/outline", json={"courseId": course_id(courses), "topic": topic},
                           headers=ALICE)
        assert made.status_code == 200
    listed = client.get("/api/v1/learning-tools/outlines", params={"courseId": course_id(courses)}, headers=ALICE)
    assert [o["topic"] for o in listed.json()] == ["cells", None]       # the newest "cells" replaced "Cells"


def test_saved_outlines_are_only_listed_and_deleted_by_their_owner(courses):
    outlines = InMemoryOutlineRepository()
    client = client_with(courses, llm=FakeLLM(outline_reply()), outlines=outlines)
    made = client.post("/api/v1/learning-tools/outline", json={"courseId": course_id(courses)}, headers=ALICE).json()

    assert client.get("/api/v1/learning-tools/outlines", params={"courseId": course_id(courses)},
                      headers=BOB).status_code == 404
    assert client.delete(f"/api/v1/learning-tools/outlines/{made['id']}", headers=BOB).status_code == 404
    assert client.delete(f"/api/v1/learning-tools/outlines/{made['id']}", headers=ALICE).status_code == 204
    assert client.get("/api/v1/learning-tools/outlines", params={"courseId": course_id(courses)},
                      headers=ALICE).json() == []


def test_a_failed_outline_leaves_the_saved_one_alone(courses):
    outlines = InMemoryOutlineRepository()
    client_with(courses, llm=FakeLLM(outline_reply()), outlines=outlines).post(
        "/api/v1/learning-tools/outline", json={"courseId": course_id(courses)}, headers=ALICE)
    failed = client_with(courses, llm=FakeLLM(outline_reply(sources=(9,))), outlines=outlines).post(
        "/api/v1/learning-tools/outline", json={"courseId": course_id(courses)}, headers=ALICE)
    assert failed.status_code == 502
    assert len(outlines.for_course("alice", course_id(courses))) == 1


def test_study_sets_stop_at_the_daily_allowance_and_failed_ones_dont_count(courses, monkeypatch):
    monkeypatch.setenv("FREE_DAILY_STUDY_SETS", "1")
    get_settings.cache_clear()
    body = {"courseId": course_id(courses)}
    failed = client_with(courses, llm=FakeLLM(quiz_reply("What makes ATP?", sources=(9,)))).post(
        "/api/v1/learning-tools/quiz", json=body, headers=ALICE)
    assert failed.status_code == 502

    client = client_with(courses, llm=FakeLLM(deck_reply("What makes ATP?")))
    assert client.post("/api/v1/learning-tools/flashcards", json=body, headers=ALICE).status_code == 200
    refused = client.post("/api/v1/learning-tools/outline", json=body, headers=ALICE)
    assert refused.status_code == 429                      # one allowance shared by every study tool
    assert "study sets" in refused.json()["detail"]
