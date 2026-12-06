"""What counts as a citation in a model's answer: one definition, shared by answering and the evals."""
import re

CITATION = re.compile(r"[\[\u3010\uff3b](\d+(?:\s*,\s*\d+)*)[\]\u3011\uff3d]")   # [2], [1, 3], 【2】, ［2］


def cited_numbers(text: str) -> list[int]:
    """Every source number the text cites, in order of first appearance, without repeats."""
    numbers: list[int] = []
    for match in CITATION.finditer(text):
        for part in match.group(1).split(","):
            number = int(part)
            if number not in numbers:
                numbers.append(number)
    return numbers