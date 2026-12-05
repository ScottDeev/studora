"""Build a throwaway index of one PDF for evaluation, keeping the exact chunks it holds."""
import tempfile
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

from app.evaluation.dataset import EvalQuestion
from app.evaluation.evidence import check_evidence
from app.rag.chunking import Chunk, chunk_pages, embedding_token_counter
from app.rag.embeddings import Embedder
from app.rag.extraction import extract_pages
from app.rag.vector_store import DocumentInfo, Retriever, VectorStore

EVAL_OWNER = "eval"


@dataclass
class EvalIndex:
    """What an eval needs from its index: the chunks it holds and a way to search them."""

    chunks: list[Chunk]
    retrieve: Retriever
    embedding_model: str


@contextmanager
def eval_index(
    questions: list[EvalQuestion], pdf_path: Path, chunk_size: int, chunk_overlap: int
) -> Iterator[EvalIndex]:
    """Index the PDF in a temporary store after checking every evidence snippet fits these chunks."""
    others = sorted({question.document for question in questions} - {pdf_path.name})
    if others:
        raise ValueError(f"The dataset names documents other than {pdf_path.name}: {others}")

    pages = extract_pages(pdf_path)
    chunks = chunk_pages(pages, embedding_token_counter(), chunk_size=chunk_size, overlap=chunk_overlap)
    problems = check_evidence(questions, pages, chunks)
    if problems:
        raise ValueError("The dataset doesn't fit this configuration:\n" + "\n".join(problems))

    embedder = Embedder()
    info = DocumentInfo(
        owner_id=EVAL_OWNER, course_id=EVAL_OWNER, document_id=pdf_path.stem, document_name=pdf_path.name
    )
    with tempfile.TemporaryDirectory() as index_dir:
        store = VectorStore(path=Path(index_dir), collection_name="eval")
        store.replace_document(info, chunks, embedder.embed_documents([c.text for c in chunks]), embedder.model_name)

        def retrieve(question: str, k: int):
            return store.search(embedder.embed_query(question), owner_id=EVAL_OWNER, k=k)

        yield EvalIndex(chunks=chunks, retrieve=retrieve, embedding_model=embedder.model_name)