# Studora: Technical Architecture and Implementation Blueprint

| | |
|---|---|
| **Version** | 2.1 (updated to match the implementation, 2026-12-13) |
| **Previous version** | 2.0, the original plan |
| **Architecture style** | Modular monolith with independent inference deployment |
| **Primary objective** | Demonstrate practical AI engineering expertise |
| **Companion document** | [Product Requirements](PRD.md) |

**Status markers:**

| Marker | Meaning |
|---|---|
| ✅ **Done** | Built and working as written. |
| 🟡 **Partial** | Some of it is built. |
| 🔄 **Changed** | Built differently from v2.0, and the note says why. |
| ⏳ **Planned** | Not built yet. |

Phases 1–8 of the roadmap (§20) are complete. Phase 9, hardening and deployment, is next.

### What changed since v2.0

| Area | v2.0 plan | What was built | Why |
|---|---|---|---|
| **Chunking** | 700 tokens, 100 overlap | 450 tokens, 75 overlap, sentence-aware | The embedding model reads at most 512 tokens. 450 beat 250 in the chunk-size experiment ([ADR 002](decisions/002-embedding-model-and-chunking.md)). |
| **Uploads** | Browser straight to Firebase Storage | Multipart upload to the API, stored on the backend's disk behind a `FileStorage` interface | Simpler and fully validated on the server. Firebase Storage can replace it without touching the endpoints. |
| **Free model** | Modal | `gpt-oss-20b` on Groq for now | A working baseline for the evaluations. Modal is Phase 9. |
| **Project layout** | `api/v1/…`, `database/`, `llm/providers/` | Flat `api/`, `repositories/`, and `llm/` with LiteLLM | LiteLLM already provides the provider layer, and repositories hold storage behind interfaces. |
| **Storage backends** | Firestore only | Each repository has a Firestore and an in-memory version, chosen by `DATA_BACKEND` | Fast tests and a no-setup local mode. One shared test suite runs against both. |
| **User fields** | `userType`, `feedbackRequested`, … | `users/{uid}` holds `tier` and `updatedAt`. Feedback prompt state has its own collection. | Each record has a single job. |
| **New collections** | — | `outlines`, `usageCounters`, `feedbackPrompts` | Saved outlines, daily allowances, and asking for feedback only once. |
| **Endpoints** | `/usage`, `/evaluation/run` | `/me/usage`; evaluations run as scripts | Evaluations never become a public attack surface (§16). |
| **Frontend host** | Netlify | Not decided yet | It depends on the backend host (§19). |

---

## 1. Architecture Overview

Studora is made of:

1. a Next.js frontend ✅;
2. a FastAPI backend ✅;
3. Firebase services: Authentication and Firestore ✅, and Storage ⏳;
4. the document ingestion and RAG pipeline ✅;
5. ChromaDB vector storage ✅;
6. open-weight model serving ⏳ (Modal, Phase 9);
7. OpenAI premium inference ✅ (configurable);
8. evaluation and observability components ✅.

The frontend and backend deploy separately. Model choice is kept apart from the RAG pipeline, so free and premium users can be served by different models. ✅

### 1.1 High-Level Architecture

```
                 ┌──────────────────────── Next.js frontend ────────────────────────┐
                 │  courses · chat with citations · quiz · flashcards · outline     │
                 └──────────────────────────────┬────────────────────────────────────┘
                                                │ REST + server-sent events (ID token)
┌───────────────────────────────────────────────▼──────────────────────────────────────────────┐
│ FastAPI                                                                                      │
│  upload ─▶ extract text (PyMuPDF) ─▶ split into ~450-token passages ─▶ embed ─▶ Chroma index  │
│  question ─▶ rewrite follow-ups ─▶ search (top 5) ─▶ relevance floor ─▶ grounded prompt       │
│            ─▶ model via LiteLLM (chosen by plan) ─▶ validate citations ─▶ stream + store      │
│  study tools ─▶ sample passages across the course, or search a topic ─▶ schema ─▶ checks      │
│  every request: verify token · plan from storage · daily allowance · usage and cost record   │
└───────────────┬──────────────────────────────────────────────┬───────────────────────────────┘
                │                                              │
        Firestore or memory                            Groq · OpenAI · Ollama
   (courses, chats, outlines, usage)                       (via LiteLLM)
```

| Layer | Components |
|---|---|
| Frontend | Next.js 16 (App Router), TypeScript, Tailwind 4, shadcn/ui, TanStack Query (server state), Redux Toolkit (UI state), Firebase client SDK, a server-sent events client (`eventsource-parser`) |
| Backend | FastAPI, Firebase Admin SDK, RAG orchestration, model routing, daily allowances, usage records, feedback |
| Data | Firebase Authentication, Firestore, ChromaDB (on disk), uploaded files (on disk) |
| AI | Hugging Face embedding model; Groq (`gpt-oss-20b` answers, `gpt-oss-120b` judges); OpenAI for premium; Ollama locally |
| Evaluation | Versioned datasets, retrieval and generation evaluation, a calibrated judge, a usage and cost report |

## 2. Frontend Architecture

### 2.1 Responsibilities ✅

| The frontend handles | Status |
|---|---|
| Registration, login and the session | ✅ Firebase, or local demo mode. |
| Courses, document upload and processing status | ✅ With upload progress and live status. |
| Chat, streamed answers and citations | ✅ Citation chips with hover previews, and a source panel. |
| Learning tools | ✅ Quiz, flashcards and outline tabs. |
| Free and premium indicators, and usage | ✅ The model name, and today's allowances. |
| Feedback | ✅ |

The frontend never decides permissions or which model answers. ✅

### 2.2 Project Structure 🔄

```
frontend/
├── app/
│   ├── (marketing)/        landing page
│   ├── (auth)/             login, register
│   └── (app)/              dashboard, courses/[courseId] (the course workspace)
├── components/
│   ├── app/                header, account menu
│   ├── auth/               sign-in form (Firebase or demo), auth gate, listener
│   ├── courses/            dashboard, workspace, dialogs
│   ├── documents/          upload, sources panel
│   ├── chat/               messages, composer, citations, starters
│   ├── quiz/ flashcards/ outline/ learning/   study tools and their shared setup
│   ├── feedback/           prompt card and form
│   ├── command/            ⌘K command palette
│   └── ui/                 shadcn/ui primitives
├── hooks/                  TanStack Query hooks per resource
├── lib/
│   ├── api/                HTTP client, zod schemas, server-sent events
│   ├── auth/               demo mode, safe redirects
│   ├── firebase/           auth facade (also handles demo mode)
│   ├── query/ store/       query keys, Redux slices
│   └── chat/ uploads/      stream state, upload manager
└── tests/                  Vitest, MSW and axe
```

### 2.3 Frontend Technical Requirements

| Requirement | Status |
|---|---|
| Firebase Authentication, with ID tokens on API requests | ✅ One retry with a fresh token on 401, then sign out. |
| Server-sent events streaming, interruption and errors | ✅ Stop, error and not-found states. |
| Document processing status | ✅ |
| Source references | ✅ |
| React Hook Form and Zod for forms | ✅ |
| API calls kept out of presentation components | ✅ Hooks and `lib/api`. |
| Accessibility | ✅ axe checks, keyboard use, live regions, reduced motion. |

## 3. Backend Architecture

### 3.1 Responsibilities ✅

Authentication; ownership; document processing; RAG orchestration; embeddings and retrieval; model routing; streaming; learning tools; allowances and usage; feedback.

Evaluation runs as scripts, not API endpoints. Reranking is ⏳.

### 3.2 Project Structure 🔄

```
backend/
├── app/
│   ├── main.py                 app factory, CORS, routers, startup checks
│   ├── api/                    one router per resource; dependencies; allowances; schemas
│   │   ├── chat.py courses.py documents.py conversations.py
│   │   ├── learning_tools.py feedback.py users.py health.py
│   │   └── dependencies.py allowances.py schemas.py
│   ├── core/                   config, auth (Firebase and dev tokens), entitlements, Firebase setup, startup checks
│   ├── rag/                    extraction, cleaning, chunking, embeddings, vector_store, search,
│   │                           history (follow-up rewriting), prompts, answering, citations, ingestion
│   ├── learning/               sampling, the shared generation engine, quiz, flashcards, outline
│   ├── llm/                    client (LiteLLM wrapper, usage callback), routing (per-plan model)
│   ├── repositories/           Protocol + in-memory + Firestore for each collection
│   ├── services/               courses (cascade delete), documents (processing), usage, tiers
│   ├── storage.py              file storage interface (local disk now)
│   └── evaluation/             dataset, metrics, evidence matching, judge, calibration, runners
├── evaluation/                 datasets/, results/, figures/, EXPERIMENTS.md
├── scripts/                    run_eval, run_generation_eval, run_conversation_eval, plot_results,
│                               usage_report, set_tier, llm_smoke, ingest_document, …
└── tests/                      unit/, api/, integration/ (about 420 tests)
```

The Modal serving app is a separate deployable (`inference/serve.py`), so GPU dependencies stay out of the API environment. 🟡 Written; the first deployment and its measurements are next.

## 4. Authentication and User Management

### 4.1 Firebase Authentication ✅

The frontend sends `Authorization: Bearer <Firebase ID token>`, and the backend verifies it with the Admin SDK.

**Development tokens** (`AUTH_MODE=dev`): `dev:<user id>` or `dev:<user id>:premium`. They serve tests, scripts and the frontend's demo mode. The backend refuses to start with `AUTH_MODE=dev` when `ENVIRONMENT=production`. ✅

### 4.2 User Metadata 🔄

```
users/{uid}   { "tier": "free" | "premium", "updatedAt": timestamp }
```

- **New users:** a user with no document is on the free plan. ✅
- **Admin changes:** `uv run python -m scripts.set_tier <email or uid> <free|premium>` writes the tier through the Admin SDK. `--list` shows everyone on premium. There's deliberately no endpoint for this. ✅

### 4.3 Security Requirements

| Requirement | Status |
|---|---|
| Never trust a tier sent by the client | ✅ It's read from `users/{uid}` on every request. |
| Verify tokens on every protected endpoint | ✅ |
| Restrict access to the owner's documents and conversations | ✅ Every repository method takes the owner id, and other users' resources return 404. |
| Firebase security rules | ✅ Deny all client access; only the backend, through the Admin SDK, touches Firestore. |
| Keep Admin credentials and provider keys server-side | ✅ Gitignored. |

Model access (`llm/routing.py`) and feature entitlements (`core/entitlements.py`) are separate modules. ✅

## 5. Firestore Data Model ✅

Fields are camelCase in Firestore and snake_case in Python, converted at the repository boundary. Every repository also has an in-memory version.

| Collection | Fields | Notes |
|---|---|---|
| `users` | `tier`, `updatedAt` | The document id is the Firebase uid. |
| `courses` | `ownerId`, `title`, `description`, `createdAt`, `updatedAt` | |
| `documents` | `ownerId`, `courseId`, `fileName`, `storagePath`, `fileSize`, `mimeType`, `processingStatus`, `pageCount`, `chunkCount`, `embeddingModel`, `error`, `createdAt`, `updatedAt` | Status: `pending`, `processing`, `completed` or `failed`. `error` is a message safe to show. |
| `conversations` | `ownerId`, `courseId`, `title`, `createdAt`, `updatedAt` | |
| `messages` | `ownerId`, `conversationId`, `role`, `content`, `createdAt`, `details` | Content is stored exactly as the model wrote it. `details` (assistant messages only): `modelUsed`, `modelTier`, `sourceReferences`, `abstained`, `generalKnowledge`, `invalidCitations`, `searchQuery`. |
| `outlines` | `ownerId`, `courseId`, `topic`, `topics`, `documentIds`, `createdAt` | One per course and topic, replaced when remade. `documentIds` is used to flag outlines that are out of date. |
| `usage` | `userId`, `modelTier`, `provider`, `model`, `requestType`, `inputTokens`, `outputTokens`, `latencyMs`, `estimatedCost`, `createdAt` | One per model call. `requestType` is `chat`, `quiz`, `flashcards` or `outline`. |
| `usageCounters` | `userId`, `day`, `chat`, `study`, `upload` | Id `<uid>_<YYYY-MM-DD>`, per UTC day. Counted in a transaction. |
| `feedback` | `userId`, `tier`, `rating`, `satisfaction`, `premiumInterest`, `comment`, `source`, `createdAt` | `source` is `prompt` or `menu`. |
| `feedbackPrompts` | `shownAt`, `dismissedAt`, `submittedAt` | One per user. Only the first time of each event is kept. |

**Indexes:** every query filters on equality only, with no ordering in Firestore, so no composite indexes are needed.

**Cost estimates** use prices from the settings when they're set. Otherwise they fall back to LiteLLM's price table, whose built-in fallback can be out of date. Self-hosted inference won't be counted as free: Modal costs will come from compute time. ⏳

## 6. Document Upload and Ingestion

### 6.1 Upload Strategy 🔄

`POST /api/v1/documents`, a multipart upload with `courseId` and the file. It returns 202, and processing runs in the background.

The server checks:
- **ownership** of the course;
- **the PDF signature**, not the client's content type, so it returns 415 for anything else;
- **size**, 20 MB by default, or 413;
- **the daily upload allowance**, or 429;
- **the file name**, which is used for display only. The storage path is generated by the server.

**Storage:** `LocalFileStorage` under `backend/data/uploads`, behind a `FileStorage` interface. Firebase Storage is ⏳.

### 6.2 PDF Extraction ✅

- **PyMuPDF,** page by page, with page numbers kept.
- **Whitespace normalised.**
- **Repeated headers and footers removed** by how often they repeat in an 8% edge zone across pages ([ADR 001](decisions/001-pdf-extraction.md)).
- **Scanned PDFs rejected:** fewer than half the pages have 50 or more characters.
- **Broken or password-protected PDFs** fail with a clear message.
- **Mostly-empty pages:** a warning when more than 20% of pages have little text.
- **Page limit:** 300 pages by default.

### 6.3 Chunking 🔄

- **Size:** 450 tokens, with 75 tokens of trailing sentences repeated at the start of the next chunk.
- **Sentence-aware:** sentences are packed into chunks and never split mid-sentence, unless a single sentence is too long.
- **Counted with the embedding model's own tokenizer.**

Chunk metadata in Chroma: `owner_id`, `course_id`, `document_id`, `document_name`, `page_start`, `page_end`, `chunk_index`. Each chunk keeps a page range, because chunks can cross pages.

## 7. Embedding Architecture

### 7.1 Model ✅

`BAAI/bge-small-en-v1.5` through sentence-transformers, loaded once per process, the first time it's needed. Queries get bge's retrieval instruction prefix; documents don't.

Hosted embedding inference is ⏳. In-process is enough for one instance.

### 7.2 Requirements ✅

- **Same model for documents and queries.**
- **The model is recorded** on each document (`embeddingModel`).
- **Changing the model means re-embedding:** `scripts/rebuild_index.py` finds documents embedded with another model and indexes them again.
- **Embeddings don't depend on the LLM provider.**

## 8. Vector Database and Retrieval

### 8.1 ChromaDB ✅

The `studora_documents` collection holds chunk text, embeddings and the metadata above.

Every query filters on `owner_id` and `course_id`, and optionally `document_id`. Cross-user retrieval isn't possible through the API.

### 8.2 Storage Strategy 🟡

| Data | Where |
|---|---|
| Original files | Backend disk ⏳ (Firebase Storage planned) |
| Metadata | Firestore, or memory locally |
| Vectors | Persistent Chroma on the backend's disk |

**Deployment** needs a persistent volume or managed Chroma (§19). Ephemeral disks are ruled out.

**Rebuilding indexes** from the original files and records: ✅ `scripts/rebuild_index.py` (`--check` to report only, `--all` for everything). A document needs indexing again if its chunks are missing, their count differs from its record, another model embedded them, or its processing never finished. Chunks with no document record are removed, and a document whose file is gone is marked failed and loses its chunks. Run it with the API stopped: both write the same Chroma files.

### 8.3 Retrieval Baseline ✅

- **Search:** vector similarity, top 5.
- **Relevance floor (0.5):** if the best score is below it, no sources are given to the model and the answer is "not found". It catches off-topic questions. On-topic questions that can't be answered score higher, so the prompt handles those (see `EXPERIMENTS.md`).
- **Baseline scores:** Recall@5 0.88, MRR@5 0.70, nDCG@5 0.72.

### 8.4 Hybrid Retrieval ⏳

BM25 plus vector search, judged on Recall@K and ranking against the baseline.

### 8.5 Reranking ⏳

A separate stage, judged on MRR, nDCG, recall at the final cutoff, answer quality and added latency. The baseline's misses are mostly ranking misses (the evidence sits at rank 2–5), which makes this the most promising retrieval experiment.

## 9. RAG Pipeline

### 9.1 End-to-End Flow ✅

```
question ─▶ verify token ─▶ plan from users/{uid} ─▶ check the course or conversation belongs to the user
        ─▶ take one daily question (429 if none left, sent before the stream starts)
        ─▶ load recent history ─▶ rewrite a follow-up into a standalone question (search only)
        ─▶ embed ─▶ search the user's course (top 5) ─▶ relevance floor
        ─▶ grounded prompt with numbered passages ─▶ model for the plan (LiteLLM)
        ─▶ stream tokens ─▶ check citations against the passages ─▶ sources + done events
        ─▶ save the exchange and record usage (a failed answer gives the question back)
```

Reranking is ⏳.

### 9.2 Context Construction ✅

Passages are numbered `[1]…[n]`, each with its document name and pages. Source metadata goes with each passage, so citations can be resolved and checked.

### 9.3 Prompting ✅

**Chat prompt:**
- prefer the documents, and cite each sentence;
- never invent facts about the documents;
- if the evidence isn't there, say so, then optionally add clearly labelled general knowledge;
- answer small talk plainly.

**Study tools:** structured output against a schema. The prompts give the reason behind each rule (for example, "so the longest option is never a clue") and tell the model the student can't see the passages.

**Lesson recorded in `EXPERIMENTS.md`:** moving "cite every sentence" from a global rule into one branch of the prompt raised uncited answers from 1 to 7 of 23. Making it global again brought it down to 4.

## 10. LLM Provider and Model Serving

### 10.1 Design Principle ✅

The RAG pipeline calls Studora's `LLMClient`, which wraps LiteLLM: completion, streaming, structured output, timeouts and a usage callback. No pipeline code knows the provider.

### 10.2 Free Model: Open-Weight Inference

**Now 🔄:** `groq/openai/gpt-oss-20b` with reasoning effort low. It's open-weight, but Groq serves it.

**In progress 🟡 (Phase 9):** `inference/serve.py`, a Modal app serving `Qwen/Qwen3-8B-FP8` with vLLM through an OpenAI-compatible endpoint. The backend calls it with `LLM_MODEL=hosted_vllm/qwen3-8b-fp8`, passing `INFERENCE_API_BASE` and `INFERENCE_API_KEY` to that one provider only.
- **Model and GPU:** an 8B open-weight model (Apache-2.0) in FP8 on one L4 (24 GB), with an 8k-token context. Qwen3's thinking mode is off by default, so answers come straight away and fit the token budget.
- **Why FP8:** the first deployment in bf16 measured about 14 tokens/s and a 192 s cold start. Decoding is limited by memory bandwidth, so halving the weights should roughly double the speed and halve the loading. Quality is checked with the answer evaluations.
- **Fallback (`app/llm/fallback.py`):** with `FALLBACK_LLM_MODEL` set (Groq's `gpt-oss-20b`), each request first asks the server's `/health`, cached for 15 s with a 2 s limit. If it isn't ready, the request goes to the fallback, and the check itself wakes the server. If the server fails before its first word (unavailable, timeout, connection error), the request is retried once on the fallback; a stream that has already started isn't. A wrong key or bad request is raised, not hidden. Usage records name the model that actually answered, priced at its own rates.
- **Image and weights:** the CUDA, vLLM and transformers versions from Modal's own vLLM example. Weights and vLLM's compile cache sit on Modal Volumes, so they download once.
- **Authentication:** the endpoint is public, but vLLM requires the key from the Modal secret `studora-inference` on every `/v1` request.
- **Scale-to-zero:** containers stop after 5 idle minutes; the next request pays a cold start. `--enforce-eager` trades some speed for a faster start.
- **Streaming** comes with vLLM's OpenAI-compatible API, so the chat stream works unchanged.
- **Still to do:** measure the FP8 deployment (cold start, tokens per second), then compare answer quality and cost per answer with Groq on the existing evaluations.

The candidate is chosen with the Studora evaluations, on quality, citation reliability, structured-output reliability, latency and memory. Cold and warm starts are benchmarked separately. The free compute allowance won't support unlimited users, and the docs will say so.

### 10.3 Premium Model: OpenAI ✅

- **Model:** set with `PREMIUM_LLM_MODEL`; if it's unset, premium users get the free model.
- **Keys:** server-side only.
- **Usage and cost:** tokens and cost are recorded, using the `PREMIUM_LLM_*_PRICE_PER_MILLION` prices when set.
- **Streaming and timeouts:** the same as the free model.

### 10.4 Local Development 🟡

Ollama works through LiteLLM (`ollama_chat/<model>`). The development machine (8 GB) couldn't run a 3B model usefully, so day-to-day work uses Groq. Local performance isn't taken as representative of hosted GPUs.

### 10.5 Model Router ✅

`llm/routing.py`:
- `route_for(tier)` returns a `ModelRoute`: the tier, the model, the reasoning effort and the prices.
- `client_for(tier, …)` builds the client. Learning tools use a larger output limit.

The tier always comes from storage, and the frontend can never choose a provider or model. Feature allowances are checked separately (`core/entitlements.py`).

## 11. Streaming Architecture ✅

`POST /api/v1/chat/stream`, with `Authorization: Bearer <token>`.

**Request** (`courseId` for a new conversation, `conversationId` to continue one; `message` is at most 2,000 characters):

```json
{ "courseId": "…", "conversationId": "…", "message": "Explain the Krebs cycle." }
```

**Events:**

```
event: token     data: {"content": "The Krebs cycle…"}
event: sources   data: {"sources": [{"number": 1, "documentId": "…", "documentName": "…", "pageStart": 11, "pageEnd": 12, "chunkIndex": 15, "text": "…"}]}
event: done      data: {"conversationId": "…", "abstained": false, "abstainReason": null, "generalKnowledge": false, "invalidCitations": []}
event: error     data: {"message": "Generation failed"}
```

| Requirement | Status |
|---|---|
| A 404 (not yours) or 429 (no questions left) is sent before the stream starts | ✅ |
| Client cancellation | ✅ A stopped answer is never saved. |
| Provider errors | ✅ An `error` event, and the question is given back. |
| Partial answers are never saved as complete | ✅ |
| Usage recorded for every model call | ✅ |
| Streaming from Modal | ⏳ |

## 12. Learning Tools ✅

| Endpoint | Request | Returns |
|---|---|---|
| `POST /learning-tools/quiz` | `courseId`, optional `topic`, `count` (1–10, default 5) | questions with 4 shuffled options, the correct index, an explanation and sources |
| `POST /learning-tools/flashcards` | `courseId`, optional `topic`, `count` (1–20, default 10) | cards with front, back (answer first) and sources |
| `POST /learning-tools/outline` | `courseId`, optional `topic` | topics → subtopics → key concepts, with sources. The outline is saved. |
| `GET /learning-tools/outlines?courseId=` | | saved outlines, newest first |
| `DELETE /learning-tools/outlines/{id}` | | 204 |

**Choosing passages:**
- **A topic** is searched like a chat question. If nothing clears the relevance floor, the request is a 422.
- **A whole course** is covered by a spread sample: the course's passages in reading order are cut into equal stretches, and one passage is picked from each. Longer documents get proportionally more, and each run can differ.

**Generation engine** (`learning/generation.py`), shared by all three tools:
1. One structured-output call against the tool's schema.
2. Code checks every item: the right shape, no repeats, and citations that point to passages the model was given.
3. Flawed items are dropped, not repaired.
4. If too few survive, one top-up call follows, listing what to avoid.
5. If still nothing passes, the request is a 502 with a plain message.

Outlines are checked as a whole, with no top-up, because an outline is one ordered structure.

**Allowance:** each generation uses one daily study set, given back if it fails.

Advanced or premium-only variants: ⏳.

## 13. AI Evaluation Framework

### 13.1 Evaluation Dataset 🔄

Versioned JSONL files in `backend/evaluation/datasets/`:

| File | Contents |
|---|---|
| `bio_ch4_v0` | 27 questions on OpenStax Biology 2e, Chapter 4 (CC BY 4.0): factual 8, conceptual 5, synthesis 4, comparison 5, procedural 2, unanswerable 3. Each has evidence snippets, pages and whether to abstain. |
| `conversations_v0` | follow-ups, topic switches, ambiguous messages and small talk |
| `judge_calibration_v0` | answers with known verdicts |

A relevant chunk is one that contains an evidence snippet; matching ignores case and whitespace. v2.0 asked for 50–100 questions. ⏳ A second document is next. No private user documents are used.

### 13.2 Retrieval Metrics ✅

Recall@K (as evidence recall), Precision@K, MRR and nDCG, at K = 1, 3, 5 and 10, computed in code (`app/evaluation/metrics.py`).

### 13.3 Generation Metrics

| Metric | Status |
|---|---|
| Faithfulness | ✅ The judge (`gpt-oss-120b`, reasoning medium, temperature 0) checks each sentence against the retrieved sources. It's calibrated on every run (12/12). |
| Citation precision | ✅ Judged. |
| Citation coverage and invalid citations | ✅ Computed. |
| Abstention outcomes | ✅ Correct, missed and false abstentions. |
| Relevance and correctness | ⏳ |
| Conversation evaluation | ✅ Evidence recall with and without the rewrite, and small-talk handling. |

### 13.4 Performance Metrics

| Metric | Status |
|---|---|
| Latency, tokens and cost per model call | ✅ Recorded, with `scripts/usage_report.py`. |
| Time to first token | 🟡 Logged for chat. |
| Embedding and retrieval latency, tokens per second, cold starts, GPU memory, concurrency | ⏳ |

### 13.5 Experiment Plan

| Experiment | Status |
|---|---|
| Chunk size | ✅ 450 vs 250 tokens; kept 450. |
| Prompt changes (citations, small talk) | ✅ The evaluations caught a regression. |
| Follow-up rewriting | ✅ Follow-up evidence recall 0.69 → 0.92. |
| Embedding models, hybrid retrieval, reranking, top-K, context strategies | ⏳ |
| Open-weight vs OpenAI; cold vs warm serving | ⏳ |

Every result file records its label, time, git commit and configuration. `EXPERIMENTS.md` records the observations and the decision.

### 13.6 Tooling ✅

Custom Python runners and pytest. Metrics are computed in code wherever possible; the judge is used only for faithfulness and citation support, and is itself calibrated.

## 14. Observability and Cost Tracking 🟡

| What | Status |
|---|---|
| One `usage` record per model call: plan, provider, model, request type, tokens, latency and estimated cost | ✅ |
| The usage report: per plan and request type, calls, users, tokens, median latency and cost | ✅ |
| Logs per chat answer: tokens, time to first token, total time | ✅ |
| Retrieval configuration and chunks per request; provider errors in the records | ⏳ |
| A dashboard | ⏳ |

Raw document text and messages are never logged.

## 15. Background Processing 🟡

| Requirement | Status |
|---|---|
| Processing doesn't block requests | ✅ FastAPI `BackgroundTasks`. |
| Processing status is saved | ✅ |
| Failures are reported | ✅ With a message safe to show. |
| Idempotent indexing | ✅ Re-processing replaces a document's vectors. |
| Index recovery | ✅ `scripts/rebuild_index.py` (§8.2). |
| Retry, duplicate-upload protection | ⏳ |
| Recovery for documents left "processing" by a restart | ✅ At startup, pending and processing documents are processed again in the background (`RESUME_UNFINISHED_DOCUMENTS`). |

`BackgroundTasks` isn't a durable queue. It's fine for a single instance and a demo, and the limitation will be documented (§19).

## 16. API Endpoints

All under `/api/v1`. All need a token, except `/health`.

| Method | Endpoint | Purpose | Status |
|---|---|---|---|
| GET | `/health` | liveness | ✅ |
| GET | `/me` | the caller's id, plan and model name | ✅ |
| GET | `/me/usage` | today's allowances and when they reset | 🔄 (was `/usage`) |
| POST | `/courses` | create a course | ✅ |
| GET | `/courses` | list courses | ✅ |
| GET | `/courses/{id}` | get a course | ✅ |
| DELETE | `/courses/{id}` | delete a course and everything in it | ✅ |
| PATCH | `/courses/{id}` | rename a course or change its description | ✅ |
| POST | `/documents` | upload a PDF (multipart) | 🔄 |
| GET | `/documents?courseId=` | list documents | ✅ |
| GET | `/documents/{id}` | document details and status | ✅ |
| DELETE | `/documents/{id}` | delete the record, file and vectors | ✅ |
| POST | `/chat/stream` | stream a cited answer | ✅ |
| GET | `/conversations?courseId=` | list conversations | ✅ |
| GET | `/conversations/{id}` | a conversation with its messages | ✅ |
| DELETE | `/conversations/{id}` | delete a conversation | ✅ |
| POST | `/learning-tools/quiz` | generate a quiz | ✅ |
| POST | `/learning-tools/flashcards` | generate flashcards | ✅ |
| POST | `/learning-tools/outline` | generate and save an outline | ✅ |
| GET | `/learning-tools/outlines?courseId=` | list saved outlines | ✅ |
| DELETE | `/learning-tools/outlines/{id}` | delete a saved outline | ✅ |
| GET | `/feedback/status` | whether to ask for feedback now | ✅ |
| POST | `/feedback/prompt` | record that the prompt was shown or dismissed | ✅ |
| POST | `/feedback` | submit feedback | ✅ |
| — | `/evaluation/run` | 🔄 replaced by scripts, so evaluations are never exposed | 🔄 |

**Conventions:** camelCase JSON; unknown request fields are a 422; other users' resources are a 404. The interactive docs at `/docs` are turned off in production.

**Rate limits** (`app/core/rate_limit.py`), on top of the daily allowances:
- every signed-in request: 120 a minute per user (`REQUESTS_PER_MINUTE`);
- chat and the study tools: 10 a minute per user (`MODEL_REQUESTS_PER_MINUTE`).

They answer 429 with `Retry-After`. Counts are kept in the process's memory, which suits the single instance Studora runs on; more instances would need a shared store such as Redis.

**Known limits, for deployment:**
- **Revoked or disabled accounts** keep access until their current ID token expires (at most an hour). Checking revocation would cost a call to Firebase on every request.
- **Request body size** is capped by the reverse proxy, not the app. Uploads are capped by the app at 20 MB.
- **Per-IP limits** for unauthenticated traffic belong in the reverse proxy.

## 17. Environment Variables

See [backend/.env.example](../backend/.env.example) and [frontend/.env.example](../frontend/.env.example) for the full annotated lists.

**Backend:**

```
ENVIRONMENT=development            # production refuses AUTH_MODE=dev and DATA_BACKEND=memory
FRONTEND_URL=http://localhost:3000 # the only CORS origin
AUTH_MODE=dev | firebase
DATA_BACKEND=memory | firestore
FIREBASE_PROJECT_ID=  FIREBASE_CREDENTIALS_PATH=      # service-account file outside the repo

LLM_MODEL=groq/openai/gpt-oss-20b  LLM_REASONING_EFFORT=low
LLM_INPUT_PRICE_PER_MILLION=  LLM_OUTPUT_PRICE_PER_MILLION=
PREMIUM_LLM_MODEL=  PREMIUM_LLM_REASONING_EFFORT=  PREMIUM_LLM_INPUT_PRICE_PER_MILLION=  PREMIUM_LLM_OUTPUT_PRICE_PER_MILLION=
GROQ_API_KEY=  OPENAI_API_KEY=  HF_TOKEN=

EMBEDDING_MODEL=BAAI/bge-small-en-v1.5   CHROMA_PATH=  CHROMA_COLLECTION=studora_documents
MIN_RELEVANCE_SCORE=0.5  RETRIEVAL_TOP_K=5
MAX_UPLOAD_MB=20  MAX_PAGES=300  UPLOAD_DIR=
FREE_DAILY_QUESTIONS=30  FREE_DAILY_STUDY_SETS=10  FREE_DAILY_UPLOADS=10
PREMIUM_DAILY_QUESTIONS=300  PREMIUM_DAILY_STUDY_SETS=100  PREMIUM_DAILY_UPLOADS=50
FEEDBACK_AFTER_CONVERSATIONS=3
JUDGE_MODEL=groq/openai/gpt-oss-120b  JUDGE_REASONING_EFFORT=medium
```

**Frontend:** `NEXT_PUBLIC_API_URL`, `NEXT_PUBLIC_DEMO_MODE`, and the six `NEXT_PUBLIC_FIREBASE_*` web-config values.

Modal settings: `INFERENCE_API_BASE` (the deployment's URL plus `/v1`) and `INFERENCE_API_KEY`, used only for `hosted_vllm/` models. ✅

Keys and the service account are never committed. ✅

## 18. Testing Strategy

Backend: about 420 pytest tests. Frontend: about 180 Vitest tests, plus typecheck, lint and build.

### 18.1 Unit Tests ✅

Extraction, cleaning, chunking, metadata, retrieval filters, prompts, citations, follow-up rewriting, routing, allowances, the structured-output checks for all three tools, sampling, metrics and the judge's scoring. Hybrid retrieval and reranking tests will come with those features. ⏳

### 18.2 Integration Tests

| Area | Status |
|---|---|
| Firestore persistence | ✅ One test suite runs against the in-memory and Firestore repositories, using the emulator (project `demo-studora`, which can never reach a real project). |
| ChromaDB and embeddings | ✅ Real model, temporary index. |
| API end to end | ✅ FastAPI TestClient with fakes for the model and search: auth, chat streaming, uploads, learning tools, feedback, allowances. |
| Frontend against a mocked API | ✅ MSW, including axe accessibility checks. |
| Firebase Storage, Modal, live OpenAI | ⏳ |

### 18.3 Security Tests

| Area | Status |
|---|---|
| Cross-user access to courses, documents, conversations and outlines | ✅ 404, and nothing is read. |
| Cross-user retrieval | ✅ |
| A user raising their own tier | ✅ Request fields like `tier` are rejected; the tier is never read from tokens. |
| Invalid and missing tokens | ✅ |
| Getting around the daily limits | ✅ Counted on the server, in a transaction, including simultaneous requests. |
| Production refusing dev auth and memory storage | ✅ |
| Rate limiting | ✅ Per user, per minute: 120 requests, and 10 that call a model. A refused request never uses a daily allowance. |
| Security headers | ✅ `Cache-Control: no-store`, `nosniff` and `no-referrer` on every response, streams included. |

### 18.4 Evaluation Runs ✅

Retrieval, generation and conversation evaluations run as scripts against the baseline and after changes that affect answers. The open-weight-vs-OpenAI comparison is ⏳.

## 19. Deployment Architecture ⏳

| Component | Plan |
|---|---|
| **Backend** | One container with a persistent volume (Chroma, uploads) and about 2 GB of memory for the embedding model. Leading free option: an Oracle Cloud Always Free VM. Paid alternative: a host with volumes. Serverless is ruled out: ephemeral disk, background work cut off. |
| **Frontend** | A static or edge host (for example, Vercel). |
| **Free inference** | Modal, scale-to-zero. Groq stays as a fallback. |
| **Premium inference** | OpenAI API. |
| **Auth and metadata** | Firebase Authentication and Firestore. |
| **Files** | The volume for now; Firebase Storage later. |
| **Vectors** | Chroma on the volume, or managed Chroma. |

**Operational limits to document:** a single instance; `BackgroundTasks` isn't durable; cold starts on Modal; daily allowances; a free tier isn't meant for unlimited use.

## 20. Development Roadmap

| Phase | Deliverable | Status |
|---|---|---|
| 1. Foundation | Authenticated application | ✅ |
| 2. Document management | Ingestion pipeline | ✅ Upload goes through the API (§6.1). |
| 3. Baseline RAG | Document-grounded question answering | ✅ |
| 4. LLM integration | Multi-provider generation and streaming | 🟡 LiteLLM, routing and streaming are done. The Modal service moved to Phase 9. |
| 5. Retrieval optimisation | Measurably better retrieval | 🟡 Chunk size is done. Hybrid retrieval, reranking and embedding comparisons are open. |
| 6. Evaluation framework | Reproducible evaluation suite | ✅ Built early, before optimisation, so retrieval changes could be measured. Dataset size: §13.1. |
| 7. Learning features | Outlines, flashcards and quizzes | ✅ Plus saved outlines. |
| 8. Freemium infrastructure | Plans, allowances, usage, feedback, admin | ✅ |
| 9. Hardening and deployment | Publicly demonstrable application | ⏳ Next. |
| 10. Portfolio documentation | Docs, benchmarks and a public demo | 🟡 README, ADRs, experiment log and demo video are done. Benchmarks come after Modal. |

**Phase 9 contents:**
- **Security pass:** rate limiting, and recovery for documents stuck in processing. ✅
- **Index rebuild script.** ✅
- **The Modal app,** and an open-weight vs Groq vs OpenAI comparison.
- **Dockerfile and deployment.**
- **An operational-limits document.**

## 21. Final Architecture Principles

1. Keep the RAG pipeline independent of the model provider. ✅
2. Use open-weight models to show model-serving experience. ⏳ (Modal)
3. Use OpenAI for the premium experience. ✅
4. Treat Hugging Face as the model ecosystem, not automatically as a free inference host. ✅
5. Judge Modal by a working deployment and measured results. ⏳
6. Use the same embedding configuration for indexing and querying. ✅
7. Enforce ownership throughout retrieval. ✅
8. Make retrieval evaluation part of normal development. ✅
9. Measure quality, latency and cost instead of assuming them. 🟡
10. Avoid unnecessary microservices and premature complexity. ✅
11. Keep uploaded documents and indexes recoverable. ⏳
12. Document technical decisions and experiment findings. ✅
13. Never edit the model's output. Flag problems next to it, so the evaluations measure the model. ✅ *(added in 2.1)*
14. Check structured output in code. Drop flawed items, never repair them. ✅ *(added in 2.1)*

**Technical direction:** a modular, evaluated, multi-model RAG application with open-weight and OpenAI inference and a reproducible experimentation framework. It's judged on whether it works, and on the engineering quality and evidence behind it.
