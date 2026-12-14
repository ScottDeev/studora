"""Studora's free-tier model: an open-weight LLM served with vLLM on a Modal GPU, behind an OpenAI-compatible API.

Deploy, and see the URL Modal prints:

    uvx modal deploy inference/serve.py

The backend calls it through LiteLLM with LLM_MODEL=hosted_vllm/qwen3-8b-fp8, INFERENCE_API_BASE=<that URL>/v1 and
INFERENCE_API_KEY. No backend code knows it's Modal: any OpenAI-compatible server would do.

Cost and speed, by design:
- One L4 GPU (24 GB). Modal bills per second while a container runs, not per token.
- 8-bit (FP8) weights: generating each token means reading every weight, so speed should be set by how fast the
  GPU moves memory, and FP8 halves the bytes (about 9 GB instead of 16). Measured so far it isn't faster: about
  15 tokens/s warm, about bf16's 14, because vLLM has no tuned FP8 block kernel for the L4 (see EXPERIMENTS.md).
- CUDA graphs on (no --enforce-eager): each step replays recorded GPU work instead of launching every operation
  from Python, which matters most for one user at a time. It lengthens the cold start, which the fallback covers.
- It scales to zero after SCALEDOWN_MINUTES without requests, so an idle demo costs nothing. The price is a cold
  start while the GPU starts and loads the model. Students don't wait for it: while the server isn't ready, the
  backend answers with its fallback model (FALLBACK_LLM_MODEL), and its readiness check wakes the server.
- The weights, vLLM's compile cache and Triton's compiled kernels live on Modal Volumes, so they're downloaded and
  built once, not per start. A Volume keeps only what's committed: the server commits both once it's healthy, and
  `uvx modal run inference/serve.py::download` fills the weights cache ahead of time.

Security: the endpoint is public, as a web API must be, but vLLM refuses /v1 requests without the key from the
Modal secret "studora-inference", read from the environment so it never appears in the logs (create it once: see the backend's .env.example).

Pinned to the versions Modal's own vLLM example uses, so the CUDA image, vLLM and transformers are known to work
together; upgrade them together.
"""
import json
import subprocess
import threading

import modal

MODEL = "Qwen/Qwen3-8B-FP8"       # Qwen's own 8-bit release; Apache-2.0, no Hugging Face access request needed
SERVED_NAME = "qwen3-8b-fp8"      # what the backend asks for: LLM_MODEL=hosted_vllm/qwen3-8b-fp8
GPU = "L4"
MAX_MODEL_LEN = 8192              # prompt + answer; Studora's prompts are a few thousand tokens at most
SCALEDOWN_MINUTES = 5
PORT = 8000
MINUTES = 60

image = (
    modal.Image.from_registry("nvidia/cuda:12.9.0-devel-ubuntu22.04", add_python="3.12")
    .entrypoint([])
    .uv_pip_install("vllm==0.21.0", "transformers==5.8.1")
    .env({
        "HF_XET_HIGH_PERFORMANCE": "1",
        # Triton compiles the FP8 kernels at startup (about 2 minutes on an L4). On the Volume, it's done once.
        "TRITON_CACHE_DIR": "/root/.cache/vllm/triton",
    })
)

hf_cache = modal.Volume.from_name("huggingface-cache", create_if_missing=True)
vllm_cache = modal.Volume.from_name("vllm-cache", create_if_missing=True)

app = modal.App("studora-inference")
VOLUMES = {"/root/.cache/huggingface": hf_cache, "/root/.cache/vllm": vllm_cache}


@app.function(image=image, volumes=VOLUMES, timeout=30 * MINUTES)
def download():
    """Fill the weights cache ahead of time, so no cold start downloads them: uvx modal run inference/serve.py::download"""
    from huggingface_hub import snapshot_download

    print("Cached at", snapshot_download(MODEL))
    hf_cache.commit()


def commit_when_healthy(process: subprocess.Popen) -> None:
    """Once vLLM answers /health, everything slow is on disk (weights, compiled kernels): commit it to the Volumes."""
    import time
    import urllib.request

    while process.poll() is None:
        try:
            with urllib.request.urlopen(f"http://localhost:{PORT}/health", timeout=2) as response:
                if response.status == 200:
                    hf_cache.commit()
                    vllm_cache.commit()
                    print("Committed the weights and compile caches to the Volumes")
                    return
        except OSError:
            pass
        time.sleep(5)


@app.server(
    image=image,
    gpu=GPU,
    scaledown_window=SCALEDOWN_MINUTES * MINUTES,
    startup_timeout=15 * MINUTES,        # the first start downloads the weights (about 9 GB)
    volumes=VOLUMES,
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
            "--uvicorn-log-level", "info",
        ]
        # The key goes in through VLLM_API_KEY, never as --api-key: vLLM logs every command-line argument,
        # so a key passed that way ends up in Modal's logs in plain text.
        env = {**os.environ, "VLLM_API_KEY": os.environ["INFERENCE_API_KEY"]}
        self.process = subprocess.Popen(cmd, env=env)
        threading.Thread(target=commit_when_healthy, args=(self.process,), daemon=True).start()

    @modal.exit()
    def stop(self):
        self.process.terminate()
