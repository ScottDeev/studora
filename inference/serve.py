"""Studora's free-tier model: an open-weight LLM served with vLLM on a Modal GPU, behind an OpenAI-compatible API.

Deploy, and see the URL Modal prints:

    uvx modal deploy inference/serve.py

The backend calls it through LiteLLM with LLM_MODEL=hosted_vllm/qwen3-8b, INFERENCE_API_BASE=<that URL>/v1 and
INFERENCE_API_KEY. No backend code knows it's Modal: any OpenAI-compatible server would do.

Cost and speed, by design:
- One L4 GPU (24 GB), enough for an 8B model in bf16 with an 8k-token context. Modal bills per second while a
  container runs, not per token.
- It scales to zero after SCALEDOWN_MINUTES without requests, so an idle demo costs nothing. The price is a cold
  start: the first request after a quiet spell waits while the GPU starts and loads the model (about a minute or
  two with the caches below warm; longer the very first time, while the weights download).
- The weights and vLLM's compile cache live on Modal Volumes, so they're downloaded and built once, not per start.

Security: the endpoint is public, as a web API must be, but vLLM refuses /v1 requests without the key from the
Modal secret "studora-inference", read from the environment so it never appears in the logs (create it once: see the backend's .env.example).

Pinned to the versions Modal's own vLLM example uses, so the CUDA image, vLLM and transformers are known to work
together; upgrade them together.
"""
import json
import subprocess

import modal

MODEL = "Qwen/Qwen3-8B"           # Apache-2.0, no Hugging Face access request needed
SERVED_NAME = "qwen3-8b"          # what the backend asks for: LLM_MODEL=hosted_vllm/qwen3-8b
GPU = "L4"
MAX_MODEL_LEN = 8192              # prompt + answer; Studora's prompts are a few thousand tokens at most
SCALEDOWN_MINUTES = 5
PORT = 8000
MINUTES = 60

image = (
    modal.Image.from_registry("nvidia/cuda:12.9.0-devel-ubuntu22.04", add_python="3.12")
    .entrypoint([])
    .uv_pip_install("vllm==0.21.0", "transformers==5.8.1")
    .env({"HF_XET_HIGH_PERFORMANCE": "1"})
)

hf_cache = modal.Volume.from_name("huggingface-cache", create_if_missing=True)
vllm_cache = modal.Volume.from_name("vllm-cache", create_if_missing=True)

app = modal.App("studora-inference")


@app.server(
    image=image,
    gpu=GPU,
    scaledown_window=SCALEDOWN_MINUTES * MINUTES,
    startup_timeout=15 * MINUTES,        # the first start downloads about 16 GB of weights
    volumes={"/root/.cache/huggingface": hf_cache, "/root/.cache/vllm": vllm_cache},
    secrets=[modal.Secret.from_name("studora-inference")],
    port=PORT,
    routing_region="us-east",
    target_concurrency=16,               # a demo's traffic fits one container; vLLM batches these together
    unauthenticated=True,                # reachable without Modal credentials; vLLM's API key (VLLM_API_KEY) guards /v1
)
class Server:
    @modal.enter()
    def start(self):
        import os

        cmd = [
            "vllm", "serve", MODEL,
            "--served-model-name", SERVED_NAME,
            "--host", "0.0.0.0", "--port", str(PORT),
            "--max-model-len", str(MAX_MODEL_LEN),
            # Qwen3 thinks before answering by default: slower, and the thinking eats the answer's token budget.
            # Studora's prompts want a direct answer, so thinking is off unless a request asks for it.
            "--default-chat-template-kwargs", json.dumps({"enable_thinking": False}),
            "--enforce-eager",               # skip CUDA graph capture: a faster cold start for a scale-to-zero demo
            "--uvicorn-log-level", "info",
        ]
        # The key goes in through VLLM_API_KEY, never as --api-key: vLLM logs every command-line argument,
        # so a key passed that way ends up in Modal's logs in plain text.
        env = {**os.environ, "VLLM_API_KEY": os.environ["INFERENCE_API_KEY"]}
        self.process = subprocess.Popen(cmd, env=env)

    @modal.exit()
    def stop(self):
        self.process.terminate()
