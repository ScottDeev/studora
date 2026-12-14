import json

import pytest
from fastapi.testclient import TestClient

from app.api.dependencies import get_conversation_repository, get_course_repository, get_document_search, get_llm
from app.core.config import get_settings
from app.llm.client import LLMResponse
from app.main import create_app
from app.repositories.conversations import InMemoryConversationRepository
from app.repositories.courses import InMemoryCourseRepository
from app.rag.vector_store import SearchResult

AUTH = {"Authorization": "Bearer dev:alice"}
SOURCE = SearchResult(
    text="Mitochondria make ATP.", score=0.8, document_id="bio", document_name="bio.pdf",
    page_start=11, page_end=11, chunk_index=15,
)


class FakeSearch:
    """Returns fixed results and records whose documents were searched."""

    def __init__(self, results):
        self.results = results
        self.scopes = []
        self.queries = []

    def retriever(self, owner_id, course_id=None):
        self.scopes.append((owner_id, course_id))

        def retrieve(question, k):
            self.queries.append(question)
            return self.results[:k]

        return retrieve


class FakeLLM:
    """Streams a fixed reply in small pieces, or fails partway through."""

    def __init__(self, reply="", fail=False, rewrite="unused"):
        self.reply = reply
        self.fail = fail
        self.rewrite = rewrite
        self.called = False
        self.streamed = []

    def complete(self, messages):
        """Used for rewriting follow-up questions."""
        return LLMResponse(text=self.rewrite, model="fake", prompt_tokens=50, completion_tokens=8,
                           latency_seconds=0.0, cost_usd=None)

    async def stream(self, messages):
        self.called = True
        self.streamed.append(messages)
        for start in range(0, len(self.reply), 4):
            yield self.reply[start:start + 4]
        if self.fail:
            raise RuntimeError("provider timed out: secret detail")
        yield LLMResponse(text=self.reply, model="fake", prompt_tokens=100, completion_tokens=10,
                          latency_seconds=0.5, first_token_seconds=0.1, cost_usd=None)


def client_with(search, llm, courses=None, conversations=None):
    """An app with fake search and model, and its own empty (or given) course and conversation stores."""
    courses = courses or InMemoryCourseRepository()
    conversations = conversations or InMemoryConversationRepository()
    app = create_app()
    app.dependency_overrides[get_document_search] = lambda: search
    app.dependency_overrides[get_llm] = lambda: llm
    app.dependency_overrides[get_course_repository] = lambda: courses
    app.dependency_overrides[get_conversation_repository] = lambda: conversations
    return TestClient(app)


def read_events(response):
    """Parse an SSE body into (event, data) pairs, skipping keep-alive comments."""
    events = []
    for block in response.text.strip().split("\n\n"):
        lines = [line for line in block.splitlines() if not line.startswith(":")]
        if not lines:
            continue
        fields = dict(line.split(": ", 1) for line in lines)
        events.append((fields.get("event"), json.loads(fields["data"])))
    return events


def test_streams_tokens_then_sources_then_done():
    llm = FakeLLM("Mitochondria make ATP [1][7].")
    response = client_with(FakeSearch([SOURCE]), llm).post(
        "/api/v1/chat/stream", headers=AUTH, json={"message": "What makes ATP?"},
    )

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/event-stream")
    events = read_events(response)
    names = [name for name, _ in events]
    assert names == ["token"] * (len(names) - 2) + ["sources", "done"]
    assert "".join(data["content"] for name, data in events if name == "token") == llm.reply
    assert events[-2][1] == {"sources": [
        {"number": 1, "documentId": "bio", "documentName": "bio.pdf", "pageStart": 11, "pageEnd": 11,
         "text": "Mitochondria make ATP."},
    ]}
    done = events[-1][1]
    assert done.pop("conversationId")
    assert done == {"abstained": False, "abstainReason": None, "generalKnowledge": False, "invalidCitations": [7]}


def test_searches_only_the_callers_documents_in_their_course():
    courses = InMemoryCourseRepository()
    course = courses.create("alice", "Biology")
    search = FakeSearch([SOURCE])
    client_with(search, FakeLLM("ATP [1]."), courses=courses).post(
        "/api/v1/chat/stream", headers=AUTH, json={"message": "What makes ATP?", "courseId": course.id},
    )
    assert search.scopes == [("alice", course.id)]


def test_the_exchange_is_saved_and_the_conversation_continues():
    conversations = InMemoryConversationRepository()
    client = client_with(FakeSearch([SOURCE]), FakeLLM("Mitochondria make ATP [1]."), conversations=conversations)

    first = read_events(client.post("/api/v1/chat/stream", headers=AUTH, json={"message": "What makes ATP?"}))
    conversation_id = first[-1][1]["conversationId"]
    second = read_events(client.post(
        "/api/v1/chat/stream", headers=AUTH, json={"message": "Where?", "conversationId": conversation_id},
    ))

    assert second[-1][1]["conversationId"] == conversation_id
    messages = conversations.messages("alice", conversation_id)
    assert [(m.role, m.content) for m in messages] == [
        ("user", "What makes ATP?"), ("assistant", "Mitochondria make ATP [1]."),
        ("user", "Where?"), ("assistant", "Mitochondria make ATP [1]."),
    ]
    assert messages[1].details.source_references[0].page_start == 11
    assert conversations.get("alice", conversation_id).title == "What makes ATP?"


@pytest.mark.parametrize("field, value, status", [
    ("courseId", "not-alices-course", 404),
    ("conversationId", "not-alices-conversation", 404),
])
def test_unknown_course_or_conversation_is_rejected_before_streaming(field, value, status):
    llm = FakeLLM("unused")
    response = client_with(FakeSearch([SOURCE]), llm).post(
        "/api/v1/chat/stream", headers=AUTH, json={"message": "Hi", field: value},
    )
    assert response.status_code == status
    assert not llm.called


def test_another_users_conversation_is_not_found():
    conversations = InMemoryConversationRepository()
    bobs = conversations.create("bob", None, "Bob's chat")
    response = client_with(FakeSearch([SOURCE]), FakeLLM("unused"), conversations=conversations).post(
        "/api/v1/chat/stream", headers=AUTH, json={"message": "Hi", "conversationId": bobs.id},
    )
    assert response.status_code == 404
    assert conversations.messages("bob", bobs.id) == []


def test_a_conversation_keeps_its_course():
    courses, conversations = InMemoryCourseRepository(), InMemoryConversationRepository()
    biology, chemistry = courses.create("alice", "Biology"), courses.create("alice", "Chemistry")
    chat = conversations.create("alice", biology.id, "ATP")
    response = client_with(FakeSearch([SOURCE]), FakeLLM("unused"), courses, conversations).post(
        "/api/v1/chat/stream", headers=AUTH,
        json={"message": "Hi", "conversationId": chat.id, "courseId": chemistry.id},
    )
    assert response.status_code == 400


def test_requires_a_token_and_never_reaches_the_model():
    llm = FakeLLM("unused")
    response = client_with(FakeSearch([SOURCE]), llm).post("/api/v1/chat/stream", json={"message": "Hi"})
    assert response.status_code == 401
    assert not llm.called


@pytest.mark.parametrize("body", [
    {"message": "   "},
    {"message": "x" * 2001},
    {"message": "Hi", "courseId": "../other-user"},
    {"message": "Hi", "model": "gpt-5"},
])
def test_invalid_requests_are_rejected(body):
    response = client_with(FakeSearch([SOURCE]), FakeLLM("unused")).post("/api/v1/chat/stream", headers=AUTH, json=body)
    assert response.status_code == 422


def test_a_failure_mid_stream_ends_with_a_generic_error_and_saves_nothing():
    conversations = InMemoryConversationRepository()
    response = client_with(FakeSearch([SOURCE]), FakeLLM("Mitochondria", fail=True), conversations=conversations).post(
        "/api/v1/chat/stream", headers=AUTH, json={"message": "What makes ATP?"},
    )
    events = read_events(response)
    assert events[-1] == ("error", {"message": "Generation failed"})
    assert "done" not in [name for name, _ in events]
    assert "secret detail" not in response.text
    assert conversations.for_owner("alice") == []


def test_a_greeting_gets_a_reply_with_no_sources():
    llm = FakeLLM("Hello! Ask me about your course materials.")
    weak = SOURCE.model_copy(update={"score": 0.2})
    events = read_events(client_with(FakeSearch([weak]), llm).post(
        "/api/v1/chat/stream", headers=AUTH, json={"message": "Hi"},
    ))
    assert "".join(data["content"] for name, data in events if name == "token") == llm.reply
    assert events[-2] == ("sources", {"sources": []})
    assert events[-1][1]["abstained"] is False

def test_a_follow_up_is_searched_as_a_standalone_question_and_answered_in_context():
    conversations = InMemoryConversationRepository()
    search = FakeSearch([SOURCE])
    llm = FakeLLM("Mitochondria make ATP [1].", rewrite="Where are mitochondria found?")
    client = client_with(search, llm, conversations=conversations)

    first = read_events(client.post("/api/v1/chat/stream", headers=AUTH, json={"message": "What do mitochondria do?"}))
    conversation_id = first[-1][1]["conversationId"]
    client.post("/api/v1/chat/stream", headers=AUTH,
                json={"message": "Where are they found?", "conversationId": conversation_id})

    assert search.queries == ["What do mitochondria do?", "Where are mitochondria found?"]
    second_call = llm.streamed[1]
    assert [m["role"] for m in second_call] == ["system", "user", "assistant", "user"]
    assert second_call[-1]["content"].endswith("Student: Where are they found?")
    saved = conversations.messages("alice", conversation_id)[-1]
    assert saved.details.search_query == "Where are mitochondria found?"

def test_questions_stop_at_the_daily_allowance_and_failed_ones_dont_count(monkeypatch):
    monkeypatch.setenv("FREE_DAILY_QUESTIONS", "1")
    get_settings.cache_clear()
    failing = client_with(FakeSearch([SOURCE]), FakeLLM("Mitochondria", fail=True))
    read_events(failing.post("/api/v1/chat/stream", headers=AUTH, json={"message": "What makes ATP?"}))

    client = client_with(FakeSearch([SOURCE]), FakeLLM("Mitochondria make ATP [1]."))
    answered = client.post("/api/v1/chat/stream", headers=AUTH, json={"message": "What makes ATP?"})
    assert read_events(answered)[-1][0] == "done"          # the failed question was given back
    refused = client.post("/api/v1/chat/stream", headers=AUTH, json={"message": "And ribosomes?"})
    assert refused.status_code == 429                      # before any stream starts
    assert "today's questions" in refused.json()["detail"]


def test_a_rate_limited_question_is_refused_before_it_uses_the_daily_allowance(monkeypatch):
    monkeypatch.setenv("MODEL_REQUESTS_PER_MINUTE", "1")
    get_settings.cache_clear()
    client = client_with(FakeSearch([SOURCE]), FakeLLM("Mitochondria make ATP [1]."))
    read_events(client.post("/api/v1/chat/stream", headers=AUTH, json={"message": "What makes ATP?"}))

    refused = client.post("/api/v1/chat/stream", headers=AUTH, json={"message": "And ribosomes?"})

    assert refused.status_code == 429 and refused.json()["detail"].startswith("Too many requests")
    assert client.get("/api/v1/me/usage", headers=AUTH).json()["allowances"]["chat"]["used"] == 1


def test_the_stream_keeps_its_own_cache_header_and_gets_the_security_headers():
    client = client_with(FakeSearch([SOURCE]), FakeLLM("Mitochondria make ATP [1]."))
    response = client.post("/api/v1/chat/stream", headers=AUTH, json={"message": "What makes ATP?"})
    read_events(response)
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers.get_list("cache-control") == [response.headers["cache-control"]]   # never doubled
