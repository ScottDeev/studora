"""Index a local PDF into ChromaDB for development (stands in for the upload flow until the API exists)."""
import argparse
import logging
from pathlib import Path

from app.rag.chunking import embedding_token_counter
from app.rag.embeddings import Embedder
from app.rag.ingestion import ingest_document
from app.rag.vector_store import DocumentInfo, VectorStore

DEV_OWNER = "dev-user"
DEV_COURSE = "dev-course"

if __name__ == "__main__":
    logging.basicConfig(level=logging.WARNING, format="%(levelname)s %(name)s: %(message)s")
    logging.getLogger("app").setLevel(logging.INFO)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pdf", type=Path, help="path to a PDF")
    parser.add_argument("--owner", default=DEV_OWNER, help="owner id to store on the chunks")
    parser.add_argument("--course", default=DEV_COURSE, help="course id to store on the chunks")
    args = parser.parse_args()

    info = DocumentInfo(
        owner_id=args.owner, course_id=args.course, document_id=args.pdf.stem, document_name=args.pdf.name
    )
    store = VectorStore()
    report = ingest_document(args.pdf, info, Embedder(), store, embedding_token_counter())
    print(report.model_dump_json(indent=2))
    print(f"The index now holds {store.count(info.document_id)} chunks for this document")