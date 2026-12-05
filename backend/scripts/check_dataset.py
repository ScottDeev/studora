"""Check an eval dataset's evidence snippets against the PDF it was written for."""
import argparse
from pathlib import Path

from app.evaluation.dataset import load_dataset
from app.evaluation.evidence import check_evidence
from app.rag.chunking import chunk_pages, embedding_token_counter
from app.rag.extraction import extract_pages

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dataset", type=Path, help="path to a .jsonl dataset")
    parser.add_argument("pdf", type=Path, help="path to the PDF the dataset was written for")
    args = parser.parse_args()

    questions = load_dataset(args.dataset)
    others = sorted({question.document for question in questions} - {args.pdf.name})
    if others:
        raise SystemExit(f"The dataset names documents other than {args.pdf.name}: {others}")

    pages = extract_pages(args.pdf)
    chunks = chunk_pages(pages, embedding_token_counter())
    problems = check_evidence(questions, pages, chunks)
    for problem in problems:
        print(problem)
    snippets = sum(len(question.evidence) for question in questions)
    print(f"{len(questions)} questions, {snippets} snippets, {len(problems)} problems")
    raise SystemExit(1 if problems else 0)