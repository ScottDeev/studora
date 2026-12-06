import json

import pytest
from fastapi.testclient import TestClient

from app.api.dependencies import get_document_search, get_llm
from app.llm.client import LLMResponse
from app.main import create_app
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

    def retriever(self, owner_id, course_id=None):
        self.scopes.append((owner_id, course_id))
        return lambda question, k: self.results[:k]


class FakeLLM:
    """Streams a fixed reply in small pieces, or fails partway through."""

    def __init__(self, reply="", fail=False):
        self.reply = reply
        self.fail = fail
        self.called = False

    async def stream(self, messages):
        self.called = True
        for start in range(0, len(self.reply), 4):
            yield self.reply[start:start + 4]
        if self.fail:
            raise RuntimeError("provider timed out: secret detail")
        yield LLMResponse(text=self.reply, model="fake", prompt_tokens=100, completion_tokens=10,
                          latency_seconds=0.5, first_token_seconds=0.1, cost_usd=None)


def client_with(search, llm):
    app = create_app()
    app.dependency_overrides[get_document_search] = lambda: search
    app.dependency_overrides[get_llm] = lambda: llm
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
        "/api/v1/chat/stream", headers=AUTH, json={"message": "What makes ATP?", "conversationId": "c1"},
    )

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/event-stream")
    events = read_events(response)
    names = [name for name, _ in events]
    assert names == ["token"] * (len(names) - 2) + ["sources", "done"]
    assert "".join(data["content"] for name, data in events if name == "token") == llm.reply
    assert events[-2][1] == {"sources": [
        {"number": 1, "documentId": "bio", "documentName": "bio.pdf", "pageStart": 11, "pageEnd": 11},
    ]}
    assert events[-1][1] == {
        "conversationId": "c1", "abstained": False, "abstainReason": None, "generalKnowledge": False,
        "invalidCitations": [7],
    }


def test_searches_only_the_callers_documents():
    search = FakeSearch([SOURCE])
    client_with(search, FakeLLM("ATP [1].")).post(
        "/api/v1/chat/stream", headers=AUTH, json={"message": "What makes ATP?", "courseId": "bio-101"},
    )
    assert search.scopes == [("alice", "bio-101")]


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


def test_a_failure_mid_stream_ends_with_a_generic_error():
    response = client_with(FakeSearch([SOURCE]), FakeLLM("Mitochondria", fail=True)).post(
        "/api/v1/chat/stream", headers=AUTH, json={"message": "What makes ATP?"},
    )
    events = read_events(response)
    assert events[-1] == ("error", {"message": "Generation failed"})
    assert "done" not in [name for name, _ in events]
    assert "secret detail" not in response.text


def test_a_greeting_gets_a_reply_with_no_sources():
    llm = FakeLLM("Hello! Ask me about your course materials.")
    weak = SOURCE.model_copy(update={"score": 0.2})
    events = read_events(client_with(FakeSearch([weak]), llm).post(
        "/api/v1/chat/stream", headers=AUTH, json={"message": "Hi"},
    ))
    assert "".join(data["content"] for name, data in events if name == "token") == llm.reply
    assert events[-2] == ("sources", {"sources": []})
    assert events[-1][1]["abstained"] is False