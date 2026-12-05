"""Clean raw PDF text blocks into readable paragraphs."""
import re
import unicodedata

WHITESPACE = re.compile(r"\s+")
INVISIBLE = re.compile(r"[\u00ad\u200b\u200c\u200d\u2060\ufeff]")   # soft hyphen, zero-width characters, BOM


def clean_block(text: str) -> str:
    """Turn one PDF text block into a single clean paragraph."""
    text = unicodedata.normalize("NFKC", text)
    text = INVISIBLE.sub("", text)
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    paragraph = ""
    for line in lines:
        hyphenated = paragraph.endswith("-") and not paragraph.endswith(" -")
        separator = "" if not paragraph or hyphenated else " "
        paragraph += separator + line
    return WHITESPACE.sub(" ", paragraph)