"""Pick passages that cover a whole course, for learning tools that can't read all of it at once."""
import random

from app.rag.vector_store import Passage


def spread_sample(passages: list[Passage], count: int, rng: random.Random | None = None) -> list[Passage]:
    """One passage from each of `count` equal stretches of the course, in reading order.

    The course is read as one sequence, document after document, and cut into `count` stretches of
    (almost) equal length; a random passage is taken from each. So every part of the course is
    represented, longer documents get more picks than shorter ones, and each run picks differently.
    """
    if count < 1:
        raise ValueError("count must be at least 1")
    if len(passages) <= count:
        return list(passages)
    rng = rng or random.Random()
    total = len(passages)
    return [passages[rng.randrange(i * total // count, (i + 1) * total // count)] for i in range(count)]