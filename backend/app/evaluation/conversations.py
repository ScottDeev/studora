"""Conversation evals: does rewriting help follow-ups without hurting new questions, and does small talk get a reply?"""
from pathlib import Path
from statistics import mean
from typing import Literal

from pydantic import BaseModel, model_validator

from app.evaluation.dataset import EvalQuestion
from app.evaluation.evidence import normalize
from app.evaluation.runner import evaluate_question
from app.llm.client import LLMClient
from app.rag.answering import answer_question
from app.rag.chunking import Chunk
from app.rag.history import search_query_for
from app.rag.vector_store import Retriever

CaseKind = Literal["small_talk", "follow_up", "topic_switch", "ambiguous"]
K = 5


class Turn(BaseModel):
    role: Literal["user", "assistant"]
    content: str


class ConversationCase(BaseModel):
    """A message sent after some history. Retrieval cases name the dataset question the student means."""

    id: str
    kind: CaseKind
    history: list[Turn] = []
    message: str
    target: str | None = None
    note: str = ""

    @model_validator(mode="after")
    def target_matches_kind(self) -> "ConversationCase":
        """Small talk has nothing to retrieve; every other kind is a follow-on question with a target."""
        if self.kind == "small_talk" and self.target is not None:
            raise ValueError(f"{self.id}: small talk has no target question")
        if self.kind != "small_talk" and (self.target is None or not self.history):
            raise ValueError(f"{self.id}: a {self.kind} case needs history and a target question")
        return self


def load_cases(path: Path, questions: list[EvalQuestion]) -> list[ConversationCase]:
    """Read the cases and check each target is an answerable question in the dataset."""
    with path.open(encoding="utf-8") as file:
        cases = [ConversationCase.model_validate_json(line) for line in file if line.strip()]
    answerable = {question.id for question in questions if not question.should_abstain}
    unknown = [case.id for case in cases if case.target is not None and case.target not in answerable]
    if unknown:
        raise ValueError(f"Cases whose target isn't an answerable question in the dataset: {unknown}")
    return cases


class RewriteResult(BaseModel):
    """What was searched for a follow-on message, and how much of the target's evidence each search found."""

    id: str
    kind: CaseKind
    message: str
    search_query: str
    rewritten: bool
    raw_recall: float
    rewrite_recall: float


class SmallTalkResult(BaseModel):
    """The reply to a greeting or thanks, and whether it behaved like small talk should."""

    id: str
    message: str
    reply: str
    abstained: bool
    citations: int
    general_knowledge: bool

    @property
    def passed(self) -> bool:
        return not self.abstained and self.citations == 0 and not self.general_knowledge


def history_messages(case: ConversationCase) -> list[dict[str, str]]:
    return [turn.model_dump() for turn in case.history]


def evidence_recall(question: EvalQuestion, query: str, retrieve: Retriever, chunks: list[Chunk]) -> float:
    """Recall@K of the target's evidence when searching with this query instead of the question's own wording."""
    result = evaluate_question(question.model_copy(update={"question": query}), retrieve, chunks, ks=(K,))
    return result.scores[K].recall


def evaluate_rewrite(
    case: ConversationCase, target: EvalQuestion, retrieve: Retriever, chunks: list[Chunk], rewriter: LLMClient
) -> RewriteResult:
    """Search with the raw message and with its rewrite, and score both against the target's evidence."""
    search_query = search_query_for(case.message, history_messages(case), rewriter)
    rewritten = normalize(search_query).rstrip(".?! ") != normalize(case.message).rstrip(".?! ")
    raw_recall = evidence_recall(target, case.message, retrieve, chunks)
    rewrite_recall = evidence_recall(target, search_query, retrieve, chunks) if rewritten else raw_recall
    return RewriteResult(id=case.id, kind=case.kind, message=case.message, search_query=search_query,
                         rewritten=rewritten, raw_recall=raw_recall, rewrite_recall=rewrite_recall)


def evaluate_small_talk(case: ConversationCase, retrieve: Retriever, llm: LLMClient) -> SmallTalkResult:
    """Answer the message as the chat endpoint would, then check it got a plain reply."""
    answer = answer_question(case.message, retrieve, llm, history=history_messages(case))
    return SmallTalkResult(id=case.id, message=case.message, reply=answer.text, abstained=answer.abstained,
                           citations=len(answer.citations) + len(answer.invalid_citations),
                           general_knowledge=answer.general_knowledge)


class KindSummary(BaseModel):
    cases: int
    rewritten: int
    raw_recall: float
    rewrite_recall: float


def summarize_rewrites(results: list[RewriteResult]) -> dict[str, KindSummary]:
    """Per kind: how many messages were rewritten, and mean recall searching raw versus rewritten."""
    groups: dict[str, list[RewriteResult]] = {}
    for result in results:
        groups.setdefault(result.kind, []).append(result)
    return {
        kind: KindSummary(
            cases=len(group),
            rewritten=sum(result.rewritten for result in group),
            raw_recall=mean(result.raw_recall for result in group),
            rewrite_recall=mean(result.rewrite_recall for result in group),
        )
        for kind, group in groups.items()
    }