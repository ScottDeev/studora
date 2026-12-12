"""The loop every learning tool shares: one structured call, checks, then one top-up call for what was dropped.

A tool (quiz, flashcards) supplies its prompt, the schema the model fills in, and its checks; see Tool.
"""
import logging
import random
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, Generic, TypeVar

import litellm
from pydantic import BaseModel, ValidationError

from app.core.config import get_settings
from app.llm.client import JSON_REJECTED, LLMClient, LLMResponse, Message
from app.llm.routing import client_for
from app.rag.prompts import format_sources
from app.rag.vector_store import Passage
from app.rag.answering import Citation
from app.repositories.users import Tier

logger = logging.getLogger(__name__)

ATTEMPTS = 2     # the second asks only for the items still missing

Item = TypeVar("Item")


class GenerationError(Exception):
    """No usable items could be written from these passages."""


@dataclass(frozen=True)
class Tool(Generic[Item]):
    """What makes one learning tool different from another. Everything else is shared."""

    noun: str            # "question", "card": how requests and messages name one item
    prompt: str          # the system prompt; the same on every call, so providers can cache it
    schema: type[BaseModel]   # the reply the model must give
    # Keep the drafted items that pass, and say why each other one was dropped ("card 2: empty back").
    check: Callable[[Any, list[Passage], random.Random], tuple[list[Item], list[str]]]
    text: Callable[[Item], str]   # what an item says, as written: shown to the model, and compared for repeats


@dataclass
class Generated(Generic[Item]):
    """The checked items, why any drafted ones were dropped, and every model call it took (for usage and cost)."""

    items: list[Item]
    rejected: list[str]
    llm: list[LLMResponse]


def same_text(text: str) -> str:
    """Text compared for repeats: case, spacing and end punctuation don't make two texts different."""
    return " ".join(text.split()).casefold().rstrip(".?!")

def source_problem(numbers: list[int], passage_count: int) -> str | None:
    """Why an item's passage numbers can't be trusted, or None. It must cite at least one passage it was given."""
    if not numbers:
        return "cites no passage"
    for number in numbers:
        if not 1 <= number <= passage_count:
            return f"cites passage {number}, which it wasn't given"
    return None


def cite(numbers: list[int], passages: list[Passage]) -> list[Citation]:
    """The cited passages, each once in the order first cited, with document, pages and text. Check them first."""
    return [Citation(number=n, **passages[n - 1].model_dump()) for n in dict.fromkeys(numbers)]

def learning_client(tier: Tier = "free", on_response: Callable[[LLMResponse], None] | None = None) -> LLMClient:
    """This tier's model, with room for a whole set of items (and its reasoning) in one reply."""
    return client_for(tier, max_tokens=get_settings().learning_max_tokens, on_response=on_response)


def build_messages(
    tool: Tool,
    passages: list[Passage],
    count: int,
    topic: str | None = None,
    written: list[str] | None = None,
    problems: list[str] | None = None,
) -> list[Message]:
    """The rules, then the numbered passages and what to write: how many, on what, and what to avoid this time."""
    parts = [f"<sources>\n{format_sources(passages)}\n</sources>"]
    if topic:
        parts.append(f"Focus on this topic: {topic}")
    if written:
        parts.append(f"These {tool.noun}s are already written. Don't repeat them:\n" + "\n".join(f"- {w}" for w in written))
    if problems:
        parts.append(f"Some earlier {tool.noun}s were dropped. Avoid these mistakes:\n" + "\n".join(f"- {p}" for p in problems))
    parts.append(f"Write {count} {tool.noun}{'' if count == 1 else 's'}.")
    return [
        {"role": "system", "content": tool.prompt},
        {"role": "user", "content": "\n\n".join(parts)},
    ]


def draft(schema: type[BaseModel], messages: list[Message], llm: LLMClient) -> tuple[Any, LLMResponse | None, str | None]:
    """One structured call: the parsed draft and the response, or the reason there is no draft."""
    try:
        response = llm.complete(messages, response_format=schema)
    except litellm.BadRequestError as error:
        if JSON_REJECTED not in str(error):
            raise
        return None, None, "the reply wasn't valid JSON"
    try:
        return schema.model_validate_json(response.text), response, None
    except ValidationError:
        return None, response, "the reply didn't match the schema"


def generate(
    tool: Tool[Item],
    passages: list[Passage],
    llm: LLMClient,
    count: int,
    topic: str | None = None,
    rng: random.Random | None = None,
) -> Generated[Item]:
    """Ask for `count` items; if checks drop some, ask once more for the rest. GenerationError if none survive."""
    if not passages:
        raise GenerationError("There are no passages to write from.")
    rng = rng or random.Random()
    items: list[Item] = []
    rejected: list[str] = []       # "attempt 1, question 3: options repeat", for the logs and evaluation
    problems: list[str] = []       # the bare reasons, told to the model on the next attempt
    responses: list[LLMResponse] = []

    for attempt in range(1, ATTEMPTS + 1):
        messages = build_messages(tool, passages, count - len(items), topic,
                                  written=[tool.text(item) for item in items], problems=problems)
        parsed, response, failure = draft(tool.schema, messages, llm)
        if response is not None:
            responses.append(response)
        if failure is not None:
            rejected.append(f"attempt {attempt}: {failure}")
            problems.append(failure)
            continue

        kept, reasons = tool.check(parsed, passages, rng)
        rejected += [f"attempt {attempt}, {reason}" for reason in reasons]
        problems += [reason.split(": ", 1)[1] for reason in reasons]
        seen = {same_text(tool.text(item)) for item in items}
        for item in kept:
            if same_text(tool.text(item)) in seen:
                rejected.append(f"attempt {attempt}: repeated an earlier {tool.noun}")
                continue
            seen.add(same_text(tool.text(item)))
            items.append(item)
        if len(items) >= count:
            break

    if rejected:
        logger.info("%ss: kept %d of %d asked; dropped: %s", tool.noun, min(len(items), count), count, "; ".join(rejected))
    if not items:
        raise GenerationError(f"The model's {tool.noun}s didn't pass the checks. Try again.")
    return Generated(items=items[:count], rejected=rejected, llm=responses)