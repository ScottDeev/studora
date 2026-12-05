"""Search the ChromaDB index as one owner (development tool)."""
import argparse

from app.rag.embeddings import Embedder
from app.rag.vector_store import VectorStore

DEV_OWNER = "dev-user"

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("question")
    parser.add_argument("--owner", default=DEV_OWNER, help="whose documents to search")
    parser.add_argument("--course", default=None, help="limit the search to one course")
    parser.add_argument("--k", type=int, default=None, help="number of results (default: settings)")
    args = parser.parse_args()

    query_vector = Embedder().embed_query(args.question)
    results = VectorStore().search(query_vector, owner_id=args.owner, course_id=args.course, k=args.k)
    if not results:
        print("No results.")
    for result in results:
        pages = f"pp. {result.page_start}-{result.page_end}"
        print(f"{result.score:.3f}  {result.document_name} {pages}  {repr(result.text[:100])}")