"""Send one short prompt to the configured LLM and show the reply, tokens, latency and cost."""
import argparse

from app.llm.client import LLMClient

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", help="use this model instead of LLM_MODEL from .env")
    args = parser.parse_args()

    client = LLMClient(model=args.model)
    response = client.complete([{"role": "user", "content": "In one sentence, what does a mitochondrion do?"}])
    print(response.model_dump_json(indent=2))