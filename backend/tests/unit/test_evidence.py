from app.evaluation.dataset import EvalQuestion
from app.evaluation.evidence import check_evidence, matched_snippets
from app.rag.chunking import Chunk
from app.rag.extraction import Page


def make_question(evidence: list[str], pages: list[int]) -> EvalQuestion:
    return EvalQuestion(
        id="q01", question="?", category="factual", document="doc.pdf",
        evidence=evidence, pages=pages, reference_answer="answer",
    )


def make_chunk(text: str, index: int = 0) -> Chunk:
    return Chunk(text=text, chunk_index=index, page_start=1, page_end=1, token_count=len(text.split()))


def test_matching_ignores_case_and_whitespace():
    text = "The inner layer\nhas  folds called CRISTAE."
    assert matched_snippets(text, ["the inner layer has folds called cristae"]) == {0}


def test_matching_folds_ligatures_and_curly_quotes():
    text = "the RER\u2019s lumen has \ufb01ngerlike folds"
    assert matched_snippets(text, ["RER's lumen", "fingerlike folds"]) == {0, 1}


def test_matching_returns_only_the_snippets_found():
    text = "Mitochondria make ATP. Chloroplasts capture light."
    assert matched_snippets(text, ["capture light", "store calcium", "make ATP"]) == {0, 2}


def test_consistent_dataset_has_no_problems():
    pages = [Page(page_number=1, text="Cells are small."), Page(page_number=2, text="Mitochondria make ATP.")]
    chunks = [make_chunk("Cells are small. Mitochondria make ATP.")]
    assert check_evidence([make_question(["make ATP"], [2])], pages, chunks) == []


def test_reports_snippet_missing_from_document():
    pages = [Page(page_number=1, text="Mitochondria make ATP.")]
    problems = check_evidence([make_question(["store calcium"], [1])], pages, [make_chunk("Mitochondria make ATP.")])
    assert len(problems) == 1 and "not found" in problems[0]


def test_reports_snippet_on_the_wrong_page():
    pages = [Page(page_number=1, text="Mitochondria make ATP."), Page(page_number=2, text="Other text.")]
    problems = check_evidence([make_question(["make ATP"], [2])], pages, [make_chunk("Mitochondria make ATP.")])
    assert len(problems) == 1 and "not on pages" in problems[0]


def test_reports_snippet_split_across_chunks():
    pages = [Page(page_number=1, text="Mitochondria make ATP.")]
    chunks = [make_chunk("Mitochondria make", 0), make_chunk("ATP.", 1)]
    problems = check_evidence([make_question(["make ATP"], [1])], pages, chunks)
    assert len(problems) == 1 and "chunk boundary" in problems[0]