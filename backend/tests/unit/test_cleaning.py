from app.rag.cleaning import clean_block


def test_joins_wrapped_lines_into_one_paragraph():
    raw = "use a beam of electrons instead of a beam of \nlight. \n"

    assert clean_block(raw) == "use a beam of electrons instead of a beam of light."


def test_line_ending_in_hyphen_joins_without_space():
    assert clean_block("cell-\nspecific proteins") == "cell-specific proteins"


def test_collapses_repeated_whitespace():
    assert clean_block("plasma   membrane\t proteins") == "plasma membrane proteins"


def test_normalizes_ligatures_and_non_breaking_spaces():
    assert clean_block("speci\ufb01c\u00a0cells") == "specific cells"


def test_blank_block_becomes_empty_string():
    assert clean_block(" \n \n") == ""


def test_removes_invisible_characters():
    # \u25cf is the bullet "●" and \u200b is a zero-width space, as found in PRD.pdf
    assert clean_block("\u25cf\u200b Build a reusable dataset") == "\u25cf Build a reusable dataset"


def test_spaced_dash_at_line_end_is_not_a_hyphen():
    assert clean_block("Lecture 1 -\nFei-Fei Li") == "Lecture 1 - Fei-Fei Li"