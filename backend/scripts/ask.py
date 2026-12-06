"""Ask a question about your indexed documents and print the cited answer."""
import argparse

from app.llm.client import LLMClient
from app.rag.answering import answer_question
from app.rag.embeddings import Embedder
from app.rag.vector_store import VectorStore
from scripts.ingest_document import DEV_OWNER
from app.evaluation.judge import judge_client, judge_faithfulness



if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("question")
    parser.add_argument("--owner", default=DEV_OWNER, help="whose documents to search")
    parser.add_argument("--judge", action="store_true", help="also check faithfulness with the judge model")
    args = parser.parse_args()

    embedder = Embedder()
    store = VectorStore()

    def retrieve(question: str, k: int):
        return store.search(embedder.embed_query(question), owner_id=args.owner, k=k)

    answer = answer_question(args.question, retrieve, LLMClient())

    print(f"\n{answer.text}\n")
    for citation in answer.citations:
        pages = (f"p. {citation.page_start}" if citation.page_start == citation.page_end
                 else f"pp. {citation.page_start}-{citation.page_end}")
        print(f"  [{citation.number}] {citation.document_name}, {pages}")
    top = f"{answer.top_score:.3f}" if answer.top_score is not None else "none"
    if answer.abstained:
        print(f"  (abstained: {answer.abstain_reason}, top score {top})")
    if answer.invalid_citations:
            print(f"  (citations that point to no source: {answer.invalid_citations})")
    if answer.llm:
        llm = answer.llm
        print(f"  ({llm.prompt_tokens} prompt [{llm.cached_prompt_tokens or 0} cached] + {llm.completion_tokens}"
              f" completion [{llm.reasoning_tokens or 0} reasoning] tokens, {llm.latency_seconds:.2f}s,"
              f" ${llm.cost_usd or 0:.6f}, finish: {llm.finish_reason})")
        if llm.finish_reason == "length":
            print("  (warning: the answer was cut off by llm_max_tokens)")
    if args.judge and not answer.abstained:
        result = judge_faithfulness(answer.text, answer.sources, judge_client())
        precision = "n/a" if result.citation_precision is None else f"{result.citation_precision:.2f}"
        print(f"\n  faithfulness {result.faithfulness:.2f} · citation precision {precision}")
        for sentence, verdict in zip(result.sentences, result.verdicts):
            mark = "✓" if verdict.supported else "✗"
            print(f"  {mark} {sentence[:70]}…\n      {verdict.reason}")