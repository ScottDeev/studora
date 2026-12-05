"""The evaluation dataset: questions with evidence snippets, stored as JSON Lines."""
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field, model_validator

Category = Literal["factual", "conceptual", "synthesis", "comparison", "procedural", "unanswerable"]


class EvalQuestion(BaseModel):
    """One evaluation question and what a correct retrieval and answer look like."""

    id: str
    question: str
    category: Category
    document: str = Field(description="File name of the source PDF, e.g. bio_ch4_cells.pdf")
    evidence: list[str] = Field(
        default_factory=list,
        description="Short exact snippets from the extracted text that contain the answer; empty if unanswerable",
    )
    pages: list[int] = Field(default_factory=list, description="1-based pages where the evidence appears")
    reference_answer: str
    should_abstain: bool = False

    @model_validator(mode="after")
    def evidence_matches_abstention(self) -> "EvalQuestion":
        """A question must have evidence exactly when it is answerable."""
        if self.should_abstain == bool(self.evidence):
            raise ValueError(f"{self.id}: answerable questions need evidence; unanswerable ones must have none")
        return self


def load_dataset(path: Path) -> list[EvalQuestion]:
    """Read one question per line, skipping blank lines, and reject duplicate ids."""
    with path.open(encoding="utf-8") as file:
        questions = [EvalQuestion.model_validate_json(line) for line in file if line.strip()]
    ids = [question.id for question in questions]
    duplicates = sorted({qid for qid in ids if ids.count(qid) > 1})
    if duplicates:
        raise ValueError(f"Duplicate question ids in {path.name}: {duplicates}")
    return questions