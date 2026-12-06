"""Conversation history for a follow-up: the recent turns the model sees, and the standalone question used for search."""
import logging
import re

from app.llm.client import LLMClient, Message
from app.rag.citations import CITATION

logger = logging.getLogger(__name__)

MAX_HISTORY_MESSAGES = 6        # the last three exchanges: enough to resolve "it" and "they", cheap on tokens
MAX_REWRITE_CHARS = 500         # a rewritten question longer than this has gone wrong
CITATION_WITH_SPACE = re.compile(rf"\s*{CITATION.pattern}")

REWRITE_PROMPT = """You turn a student's latest message into a search query for their course materials.

Rewrite the latest message so it can be understood without the conversation: replace words like "it", "they" or "that" with what they refer to, using the conversation. Keep the student's meaning and language. If the message already stands alone, or isn't a question (a greeting or thanks), return it unchanged.

Reply with the rewritten message only."""


def strip_citations(text: str) -> str:
    """Remove [n] markers: in an old reply they point to sources from an earlier turn, not the current ones."""
    return CITATION_WITH_SPACE.sub("", text)


def recent_history(history: list[Message]) -> list[Message]:
    """The last few messages, ready to show a model again: oldest first, old citation numbers removed."""
    return [
        {"role": message["role"], "content": strip_citations(message["content"])}
        for message in history[-MAX_HISTORY_MESSAGES:]
    ]


def build_rewrite_messages(question: str, history: list[Message]) -> list[Message]:
    """The conversation as a transcript, then the latest message to rewrite."""
    speaker = {"user": "Student", "assistant": "Assistant"}
    transcript = "\n".join(f"{speaker[message['role']]}: {message['content']}" for message in recent_history(history))
    return [
        {"role": "system", "content": REWRITE_PROMPT},
        {"role": "user", "content": f"<conversation>\n{transcript}\n</conversation>\n\nLatest message: {question}"},
    ]


def search_query_for(question: str, history: list[Message], llm: LLMClient) -> str:
    """The question to search with: the message itself when there's no history, otherwise a standalone rewrite.

    If the rewrite fails or looks wrong, search with the original message: a weaker search beats a failed chat.
    """
    if not history:
        return question
    try:
        rewritten = llm.complete(build_rewrite_messages(question, history)).text.strip()
    except Exception:
        logger.warning("question rewrite failed; searching with the original message", exc_info=True)
        return question
    if not rewritten or len(rewritten) > MAX_REWRITE_CHARS:
        return question
    return rewritten