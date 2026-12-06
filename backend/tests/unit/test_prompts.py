from app.rag.prompts import (
    GENERAL_KNOWLEDGE, NO_SOURCES, NOT_FOUND, SYSTEM_PROMPT, build_messages, format_sources, page_label,
)
from app.rag.vector_store import SearchResult


def make_result(text: str, page_start: int, page_end: int, index: int = 0) -> SearchResult:
    return SearchResult(
        text=text, score=0.8, document_id="bio", document_name="bio.pdf",
        page_start=page_start, page_end=page_end, chunk_index=index,
    )


def test_page_label_for_one_page_and_a_range():
    assert page_label(make_result("x", 4, 4)) == "p. 4"
    assert page_label(make_result("x", 4, 5)) == "pp. 4-5"


def test_sources_are_numbered_in_rank_order_with_document_and_pages():
    sources = format_sources([make_result("Mitochondria make ATP.", 11, 11), make_result("Cells are small.", 5, 6)])
    assert sources == "[1] bio.pdf, p. 11\nMitochondria make ATP.\n\n[2] bio.pdf, pp. 5-6\nCells are small."


def test_messages_put_rules_in_system_and_the_message_after_sources():
    system, user = build_messages("What makes ATP?", [make_result("Mitochondria make ATP.", 11, 11)])
    assert system == {"role": "system", "content": SYSTEM_PROMPT}
    assert user["role"] == "user"
    assert user["content"].index("</sources>") < user["content"].index("Student: What makes ATP?")
    assert user["content"].endswith("Student: What makes ATP?")


def test_without_sources_the_model_is_told_none_were_found():
    _, user = build_messages("Hi", [])
    assert user["content"] == f"<sources>\n{NO_SOURCES}\n</sources>\n\nStudent: Hi"


def test_system_prompt_states_the_exact_abstention_sentence_and_label():
    assert NOT_FOUND in SYSTEM_PROMPT
    assert f'"{GENERAL_KNOWLEDGE}"' in SYSTEM_PROMPT

def test_earlier_turns_go_between_the_rules_and_the_latest_message():
    history = [{"role": "user", "content": "What do mitochondria do?"}, {"role": "assistant", "content": "Make ATP."}]
    messages = build_messages("Where?", [], history)
    assert [m["role"] for m in messages] == ["system", "user", "assistant", "user"]
    assert messages[1:3] == history
    assert messages[-1]["content"].endswith("Student: Where?")