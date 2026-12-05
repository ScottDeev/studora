"""Check the faithfulness judge against planted answers whose correct verdicts are known."""
from pathlib import Path

from pydantic import BaseModel, model_validator

from app.evaluation.generation_metrics import answer_sentences
from app.evaluation.judge import JudgeError, judge_faithfulness
from app.llm.client import LLMClient
from app.rag.vector_store import SearchResult


class CalibrationItem(BaseModel):
    """An answer with planted errors, the sources it is judged against, and the correct verdicts."""

    id: str
    sources: list[str]
    answer: str
    expected: list[bool]

    @model_validator(mode="after")
    def one_verdict_per_sentence(self) -> "CalibrationItem":
        """The expected verdicts must line up with the sentences the judge will see."""
        count = len(answer_sentences(self.answer))
        if count != len(self.expected):
            raise ValueError(f"{self.id}: answer has {count} sentences but {len(self.expected)} expected verdicts")
        return self

    def search_results(self) -> list[SearchResult]:
        """The sources in the shape the judge expects, numbered [1], [2]... in order."""
        return [
            SearchResult(text=text, score=1.0, document_id="calibration", document_name="calibration",
                         page_start=1, page_end=1, chunk_index=index)
            for index, text in enumerate(self.sources)
        ]


class CalibrationResult(BaseModel):
    """How often the judge agreed with the known verdicts."""

    agreement: float | None
    sentences: int
    disagreements: list[str]
    errors: list[str]


def load_calibration(path: Path) -> list[CalibrationItem]:
    """Read one calibration item per line, skipping blank lines."""
    with path.open(encoding="utf-8") as file:
        return [CalibrationItem.model_validate_json(line) for line in file if line.strip()]


def run_calibration(items: list[CalibrationItem], judge: LLMClient) -> CalibrationResult:
    """Judge every planted answer and compare each sentence verdict with the known one."""
    agreed = total = 0
    disagreements, errors = [], []
    for item in items:
        try:
            result = judge_faithfulness(item.answer, item.search_results(), judge)
        except JudgeError as error:
            errors.append(f"{item.id}: {error}")
            continue
        for number, (verdict, expected) in enumerate(zip(result.verdicts, item.expected), start=1):
            total += 1
            if verdict.supported == expected:
                agreed += 1
            else:
                wanted = "supported" if expected else "unsupported"
                disagreements.append(f"{item.id} S{number}: expected {wanted}; judge said: {verdict.reason}")
    return CalibrationResult(
        agreement=agreed / total if total else None, sentences=total, disagreements=disagreements, errors=errors
    )