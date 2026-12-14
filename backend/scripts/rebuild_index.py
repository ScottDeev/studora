"""Rebuild the vector index from the stored PDFs. For admins, run on the server with the API stopped.

    uv run python -m scripts.rebuild_index --check    # show what's out of date; change nothing
    uv run python -m scripts.rebuild_index            # index again what's missing or out of date
    uv run python -m scripts.rebuild_index --all      # index every document again, e.g. after changing EMBEDDING_MODEL

A document is out of date if its chunks are missing, their count doesn't match its record, they were embedded
with a different model, or its processing never finished. Chunks whose document no longer exists are removed.
Failed documents are left alone. Stop the API first: the server and this script must not write the index at once.
"""
import argparse
import logging
import sys

from app.api.dependencies import get_document_repository, get_file_storage, get_token_counter, get_vector_store
from app.core.config import get_settings
from app.rag.embeddings import Embedder
from app.services.index_rebuild import plan_rebuild, rebuild


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--check", action="store_true", help="only report what would be rebuilt")
    parser.add_argument("--all", action="store_true", help="index every document again, not only stale ones")
    args = parser.parse_args()

    settings = get_settings()
    if settings.data_backend != "firestore":
        sys.exit("DATA_BACKEND isn't firestore: document records only live inside the running server's memory, "
                 "so there's nothing this script can read. Nothing was done.")

    documents, store = get_document_repository(), get_vector_store()
    plan = plan_rebuild(documents, store, settings.embedding_model, everything=args.all)

    print(f"{plan.up_to_date} up to date, {len(plan.stale)} to index again, {len(plan.orphans)} orphaned, "
          f"{plan.failed} failed (left alone)")
    for stale in plan.stale:
        print(f"  index again  {stale.document.id}  {stale.document.file_name}: {stale.reason}")
    for orphan in plan.orphans:
        print(f"  remove       {orphan.document_id}: {orphan.chunk_count} chunks with no document record")

    if args.check or not (plan.stale or plan.orphans):
        return

    logging.basicConfig(level=logging.INFO, format="%(message)s")
    result = rebuild(plan, documents=documents, storage=get_file_storage(), embedder=Embedder(), store=store,
                     count_tokens=get_token_counter(), max_pages=settings.max_pages)
    print(f"Done: {result.completed} indexed, {len(result.failed)} failed, "
          f"{result.removed_orphans} orphaned document(s) removed")
    for document in result.failed:
        print(f"  failed  {document.id}  {document.file_name}: {document.error}")
    if result.failed:
        sys.exit(1)


if __name__ == "__main__":
    main()
