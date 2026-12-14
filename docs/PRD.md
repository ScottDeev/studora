# Studora: Product Requirements Document

| | |
|---|---|
| **Version** | 4.1 (updated to match the implementation, 2026-12-13) |
| **Previous version** | 4.0, the original plan |
| **Product category** | AI-powered learning assistant |
| **Primary objective** | AI engineering portfolio project |
| **Secondary objective** | Potential freemium educational technology product |
| **Companion document** | [Technical Specification](TECH_SPEC.md) |

**How to read this document.** Each requirement carries a status:

| Status | Meaning |
|---|---|
| ✅ **Done** | Built, tested and working as written. |
| 🟡 **Partial** | Some of it is built. The note says what's missing. |
| 🔄 **Changed** | Built differently from v4.0. The note says what changed and why. |
| ⏳ **Planned** | Not built yet. The note says when. |

The roadmap phases referred to below are in [the Technical Specification, §20](TECH_SPEC.md#20-development-roadmap). Phases 1–8 are complete; Phase 9 (hardening and deployment) is next.

### What changed since v4.0

- **Embedding model:** `BAAI/bge-small-en-v1.5`, not `all-MiniLM-L6-v2`. The Technical Specification already named it, and [ADR 002](decisions/002-embedding-model-and-chunking.md) records why.
- **Chunking:** about 450 tokens with 75 tokens of overlap, sentence-aware, not 700 and 100. bge-small reads at most 512 tokens, and the chunk-size experiment confirmed 450.
- **Free model for now:** `gpt-oss-20b`, an open-weight model, served by Groq. It stands in until the Modal deployment exists (Phase 9).
- **File storage for now:** the backend's local disk, not Firebase Storage. Uploads go through the API.
- **Evaluation dataset:** 27 questions on one textbook chapter, not 50–100. It's large enough to steer decisions, and small enough that differences under about 0.08 count as noise.
- **Plan changes:** an admin script that uses the Firebase Admin SDK, rather than manual edits in the console. Editing in the console still works.
- **Added:** outlines are saved and flagged when their course changes; daily allowances per plan; a local demo mode that runs without Firebase.

---

## 1. Product Overview

### 1.1 Product Description

Studora is an AI-powered learning assistant. It lets individual learners interact with their educational materials, understand complex concepts and generate useful learning resources.

Users upload educational PDF documents and organise them into courses. They can then ask questions about their materials and generate structured learning resources: outlines, flashcards and quizzes.

Studora uses Retrieval-Augmented Generation (RAG) to ground its answers in the uploaded documents, and gives source references for them.

The system supports several LLM providers through a model-routing architecture:

- **Free users:** open-weight models from the Hugging Face ecosystem, served on self-managed inference infrastructure, with Modal as the proposed platform. 🔄 *Until Modal is deployed (Phase 9), free users get `gpt-oss-20b`, an open-weight model served by Groq.*
- **Premium users:** OpenAI models, through the OpenAI API. ✅ *Configured with `PREMIUM_LLM_MODEL`. If that's unset, premium users get the free model.*

Both tiers use the same document ingestion, retrieval, context construction and evaluation infrastructure. ✅

### 1.2 Primary Objective

Studora's main purpose is to demonstrate practical AI engineering skill, through the design, implementation, deployment and evaluation of an end-to-end AI application. The project should demonstrate competence in:

| Competence | Status |
|---|---|
| RAG system design and implementation | ✅ |
| Document processing and intelligent retrieval | ✅ |
| Embedding models and vector search | ✅ |
| Hybrid retrieval and reranking | ⏳ Planned experiments |
| LLM orchestration and model routing | ✅ LiteLLM, with per-plan routing |
| Open-weight model deployment and inference | ⏳ Modal, Phase 9 |
| Prompt engineering and structured generation | ✅ |
| AI evaluation and experimentation | ✅ |
| Streaming AI applications | ✅ |
| Security, observability and production-oriented engineering | 🟡 Owner scoping, server-side plans and usage records are done. Hardening is in Phase 9. |

The product should be complete and usable enough to show how these technologies work together in a practical application.

### 1.3 Secondary Objective

Studora should keep a viable freemium product model that could eventually be tested with real learners. The architecture should allow future expansion without a complete redesign.

## 2. Target Users

**Primary audience:** individual learners, students and professionals who use digital educational materials. They include:

- undergraduate and postgraduate students;
- science and technology students;
- professionals studying technical subjects;
- independent learners using digital course materials.

**Initial focus:** individual users, not institutional or collaborative learning.

## 3. Product Goals

### 3.1 Functional Goals

| # | Goal | Status |
|---|---|---|
| 1 | Allow users to register and authenticate | ✅ Firebase email/password and Google sign-in. A local demo mode needs no account. |
| 2 | Allow users to create and manage courses | 🟡 Create, list, view and delete work. Renaming isn't built yet. |
| 3 | Allow users to upload text-based PDF documents | ✅ |
| 4 | Extract, process and index document content | ✅ |
| 5 | Support contextual conversations using uploaded documents | ✅ Including follow-up questions. |
| 6 | Provide relevant source references for generated answers | ✅ |
| 7 | Generate outlines, flashcards and quizzes | ✅ |
| 8 | Support streamed AI responses | ✅ Chat streams. Study tools return once complete, because their output is checked as a whole. |
| 9 | Provide separate free and premium model experiences | ✅ |
| 10 | Collect feedback after meaningful usage | ✅ |

### 3.2 AI Engineering Goals

These are core project outcomes, not optional enhancements.

**RAG engineering**

| Goal | Status |
|---|---|
| Implement document extraction, cleaning and chunking | ✅ See [ADR 001](decisions/001-pdf-extraction.md) and [ADR 002](decisions/002-embedding-model-and-chunking.md). |
| Generate and store document embeddings | ✅ |
| Implement metadata-aware vector retrieval | ✅ Filtered by owner and course, and optionally by document. |
| Introduce hybrid retrieval and evaluate its impact | ⏳ |
| Implement reranking and measure its contribution | ⏳ The baseline showed most misses are ranking misses, which points to a reranker. |
| Maintain source attribution throughout generation | ✅ |

**LLM engineering**

| Goal | Status |
|---|---|
| Implement a provider-independent model interface | ✅ LiteLLM behind Studora's own client. |
| Deploy an open-weight model | ⏳ Phase 9 (Modal). |
| Integrate OpenAI for premium inference | 🟡 Wired and configurable, not yet evaluated. |
| Support streaming responses | ✅ |
| Implement structured output generation | ✅ Schemas plus code checks. Flawed items are dropped, never repaired. |
| Handle insufficient retrieval evidence appropriately | ✅ A relevance floor, and an abstaining prompt with labelled general knowledge. |

**Evaluation**

| Goal | Status |
|---|---|
| Build a reusable RAG evaluation dataset | 🔄 27 questions, a conversation set and a judge-calibration set. |
| Measure retrieval quality independently of generation quality | ✅ |
| Evaluate answer faithfulness and relevance | 🟡 Faithfulness, using a judge checked against a calibration set. Relevance isn't measured yet. |
| Evaluate citation correctness | ✅ Citation precision and coverage. |
| Benchmark model latency and throughput | 🟡 Latency is recorded for every call. Throughput, time to first token and cold starts come with Modal. |
| Track inference costs and resource consumption | ✅ Tokens and estimated cost for every call, with a report script. |
| Document experiments and architectural decisions | ✅ `EXPERIMENTS.md` and `docs/decisions/`. |

## 4. User Types and Access

Studora requires authentication. There is no anonymous AI access. ✅

*Local demo mode signs everyone in as one free demo user. It works only with the backend's development tokens, which the backend refuses in production.*

### 4.1 Free Users

All newly registered users start on the free plan. ✅

Free users get:

| Feature | Status |
|---|---|
| Course and document management | ✅ |
| RAG conversations | ✅ |
| An open-weight LLM | 🔄 `gpt-oss-20b` on Groq for now. |
| Outlines, flashcards and quizzes | ✅ |
| Defined usage limits | ✅ Per UTC day: 30 questions, 10 study sets (outlines, quizzes and decks together) and 10 uploads. All are configurable. |

The interface must say clearly that free users are talking to an open-weight model, and that quality may differ from premium. ✅ *The chat box and the account menu name the model and say "open-weight".*

### 4.2 Premium Users

| Feature | Status |
|---|---|
| OpenAI-powered inference | ✅ Configurable. |
| Higher usage limits | ✅ 300 questions, 100 study sets and 50 uploads a day by default. |
| Advanced learning tools and deeper document analysis | ⏳ No premium-only features yet. |

Premium features are a separate entitlement layer, not decided by the model provider alone. ✅ *Model routing and daily allowances are separate modules.*

### 4.3 User Management

- **User types:** `free` and `premium`. ✅
- **Who changes them:** administrators. 🔄 *`scripts/set_tier.py` uses the Firebase Admin SDK, by email address or uid, and `--list` shows premium users. Editing `users/{uid}` in the console also works.*
- **Where the tier comes from:** the backend reads it from trusted storage on every request. ✅
- **Trust:** the frontend can never set or change a user's privileges. ✅
- **Out of scope:** premium subscriptions and payments.

## 5. Core Product Features

### 5.1 Authentication ✅

- Firebase Authentication, with registration and login (email/password and Google).
- Authenticated access to the whole application.
- The backend verifies Firebase ID tokens.
- User profiles and plans.

### 5.2 Course Management 🟡

| Users can | Status |
|---|---|
| Create, view and delete courses | ✅ Deleting a course also removes its documents, vectors, conversations and outlines. |
| Rename courses | ✅ Edit a course's title or description from its card or the course page. |
| Organise documents under courses | ✅ |

### 5.3 Document Management ✅

Users can upload PDFs, view document details and processing status, delete documents, and associate documents with courses.

Restrictions:

- **Text-based PDFs only.** Scanned PDFs are detected (less than half the pages have text) and rejected. ✅
- **No OCR** in the MVP.
- **Configurable limits:** 20 MB and 300 pages by default. ✅
- **Ownership** is enforced throughout. ✅

### 5.4 Document Ingestion ✅

The ingestion pipeline:

1. **Validates the upload:** the PDF signature and size on upload, and the page count during processing. ✅
2. **Extracts text with PyMuPDF.** ✅
3. **Cleans it:** repeated headers and footers are removed, detected by repetition across pages rather than fixed margins. ✅
4. **Keeps page numbers.** ✅
5. **Splits the text into chunks.** 🔄 Sentence-aware, about 450 tokens with 75 tokens of overlap, instead of 700 and 100.
6. **Embeds the chunks.** ✅
7. **Stores vectors and metadata in ChromaDB.** ✅
8. **Updates the processing status,** which the interface shows live. ✅

The chunk settings were tested, not assumed: 450 tokens (Recall@5 0.88) beat 250 (0.81) at the same number of passages.

### 5.5 RAG Chat ✅

Users can:

- ask questions about their materials;
- ask follow-up questions, which are rewritten into standalone questions for search;
- watch answers stream in;
- see source documents and page references, as numbered citations that open the passage;
- see and delete their conversation history;
- stop an answer partway through. A stopped answer isn't saved.

When the documents don't contain enough evidence, Studora says so. If it then adds general knowledge, it labels it. Unsupported claims are never presented as coming from the documents.

### 5.6 Learning Tools ✅

Each tool can cover the whole course or a topic the user names. A whole course is covered by sampling passages spread across every document.

| Tool | What it produces | Status |
|---|---|---|
| **Outlines** | Topics, subtopics, key concepts and source references | ✅ Saved per course and topic, opened without regenerating, and flagged when the course has changed. |
| **Flashcards** | A question, an answer and its sources | ✅ The answer comes first on the back. There's a review round for cards still being learned. |
| **Quizzes** | Multiple-choice questions with the correct answer, an explanation and sources | ✅ Instant feedback. Options are shuffled in code. |

Every generated item is checked before it's shown: the right shape, no repeats, and citations that point to passages the model was given. Flawed items are dropped, and one extra call tops the set up.

Basic versions are for everyone. Advanced versions may become premium-only. ⏳

## 6. AI Architecture Requirements

### 6.1 Shared RAG Pipeline ✅

Both plans use the same pipeline:

| # | Step | Status |
|---|---|---|
| 1 | User authentication | ✅ |
| 2 | User-tier verification | ✅ |
| 3 | Usage and entitlement checks | ✅ |
| 4 | Query processing | ✅ Follow-ups are rewritten into standalone questions. |
| 5 | Query embedding | ✅ |
| 6 | Retrieval | ✅ |
| 7 | Optional reranking | ⏳ |
| 8 | Context construction | ✅ Plus a relevance floor: weak results are withheld from the model. |
| 9 | Model selection | ✅ |
| 10 | LLM generation | ✅ |
| 11 | Source attribution | ✅ Citations are checked against the passages retrieved, and invalid ones are flagged, not removed. |
| 12 | Response streaming | ✅ |
| 13 | Usage recording | ✅ |

Changing the LLM provider doesn't duplicate the RAG implementation. ✅

### 6.2 Embedding Models 🔄

- **Model:** `BAAI/bge-small-en-v1.5`, run locally with sentence-transformers. v4.0 named `all-MiniLM-L6-v2`; see [ADR 002](decisions/002-embedding-model-and-chunking.md).
- **Consistency:** the same model and query instruction are used for documents and queries. ✅
- **Model changes:** each document records the model that embedded it, and changing the model means re-embedding. ✅
- **Alternatives:** other embedding models may be evaluated. ⏳

### 6.3 Retrieval

| Requirement | Status |
|---|---|
| ChromaDB vector similarity search, top 5 | ✅ |
| Metadata filtering | ✅ |
| Hybrid retrieval (semantic plus lexical) | ⏳ |
| Reranking | ⏳ |
| Retrieval parameter tuning | 🟡 Chunk size has been tested. Top-K and the relevance floor are documented. |
| Context selection and ordering | ⏳ |

Each enhancement has to earn its place through evaluation.

### 6.4 Model Strategy

**Free inference**

| Requirement | Status |
|---|---|
| Open-weight models from Hugging Face | 🔄 `gpt-oss-20b` is open-weight, but is served by Groq for now. |
| Self-managed model serving on Modal | ⏳ Phase 9. |
| Model chosen on quality, memory, latency and cost | ⏳ Through the existing evaluations once Modal is up. |

**Premium inference**

| Requirement | Status |
|---|---|
| OpenAI API with a configurable model | ✅ |
| Usage and cost tracking per provider | ✅ |

**Local development**

| Requirement | Status |
|---|---|
| Ollama for local experiments | ✅ Supported through LiteLLM. The 8 GB development machine couldn't run a 3B model usefully, so experiments use Groq. |

The model configuration can be replaced without touching the RAG pipeline. ✅

## 7. AI Evaluation and Experimentation

This is a core deliverable. Results and decisions are in [EXPERIMENTS.md](../backend/evaluation/EXPERIMENTS.md).

### 7.1 Evaluation Dataset 🔄

- **`bio_ch4_v0`:** 27 questions on OpenStax Biology 2e, Chapter 4 (CC BY 4.0). It covers factual, conceptual, synthesis, comparison and procedural questions, 3 that should be declined, and 2 answered only by a table. Each question has its evidence passages and pages, and whether the system should abstain.
- **`conversations_v0`:** follow-ups, topic switches, ambiguous messages and small talk.
- **`judge_calibration_v0`:** answers with known verdicts, which check the judge itself.

v4.0 asked for 50–100 questions. ⏳ A second document is planned, to reduce noise.

### 7.2 Retrieval Evaluation ✅

Recall@K, Precision@K, MRR and nDCG are implemented, and the chunking configurations have been compared. The LLM judge measures answers, not retrieval (see 7.3).

**Baseline:** Recall@5 0.88, MRR@5 0.70 and nDCG@5 0.72.

### 7.3 Generation Evaluation

| Metric | Status |
|---|---|
| Faithfulness to the retrieved context | ✅ Judged sentence by sentence by `gpt-oss-120b`, which agreed with 12 of 12 calibration cases. |
| Citation accuracy | ✅ Precision, plus coverage: the share of sentences that cite something. |
| Appropriate abstention | ✅ 3 of 3 declined. One false abstention, caused by retrieval. |
| Answer relevance and correctness | ⏳ |

Automated metrics are checked by reading real outputs as well.

### 7.4 Performance Evaluation

| Metric | Status |
|---|---|
| Total response latency, and cost per request | ✅ Recorded for every model call. |
| Time to first token | 🟡 Logged for chat answers; not yet in the usage records or a report. |
| Tokens per second, cold starts, concurrency, GPU use | ⏳ With the Modal deployment. |

### 7.5 Required Experiments

| Experiment | Status |
|---|---|
| Chunk sizes | 🔄 Ran 250 against 450 tokens; kept 450. |
| Embedding models | ⏳ |
| Vector against hybrid retrieval | ⏳ |
| With and without reranking | ⏳ |
| Top-K values | 🟡 Recall at 1, 5 and 10 is reported. |
| Open-weight against OpenAI | ⏳ |
| Context construction strategies | ⏳ |

Results are recorded, not judged by impression. ✅ Prompt changes were run too: the evaluations caught a citation regression that a greeting fix introduced.

## 8. Feedback and Product Analytics ✅

- **When to ask:** after meaningful use, once. The trigger is three conversations, and it's configurable.
- **How:** a small card that never interrupts a question. There's also "Send feedback" in the account menu at any time.
- **Fields:** a 1–5 rating, satisfaction with the answers, interest in premium, an optional comment, plus the user's plan and a timestamp, which the server adds.
- **No repeat prompts:** the backend records when the card was shown, dismissed and answered. Answering or saying "Not now" ends the asking.

## 9. Non-Functional Requirements

**Security**

| Requirement | Status |
|---|---|
| Verify Firebase ID tokens on protected endpoints | ✅ |
| Enforce course and document ownership, and prevent cross-user retrieval | ✅ Another user's resource returns 404. |
| Protect API credentials | ✅ Server-side only, never committed. |
| Validate uploads | ✅ |
| Usage limits | ✅ Daily allowances. |
| Per-minute rate limiting | ✅ Per user: 120 requests a minute, and 10 for requests that call a model. |
| Prevent users from changing their own tier | ✅ |

**Reliability**

| Requirement | Status |
|---|---|
| Handle failed document processing | ✅ A failed status, with a message safe to show. |
| Handle interrupted streams | ✅ A stopped answer isn't saved. A failed one is given back to the daily allowance; a stopped one still counts. |
| Handle provider timeouts and errors | ✅ Timeouts, plus clear 429 and 502 errors. |
| Recoverable document indexes | ✅ Uploads cut off by a restart are processed again at startup. `scripts/rebuild_index.py` rebuilds the index from the stored PDFs: missing, partial or other-model documents, or everything with `--all`. |
| No permanent user data on ephemeral storage | ⏳ A deployment decision in Phase 9. |

**Performance**

| Requirement | Status |
|---|---|
| Stream responses | ✅ |
| Process documents in the background | ✅ |
| Load the embedding model only when needed | ✅ |
| Measure retrieval and inference latency separately | 🟡 |

**Maintainability**

| Requirement | Status |
|---|---|
| Modular backend | ✅ |
| Provider-independent LLM interface | ✅ |
| Configurable model settings | ✅ |
| Automated tests | ✅ About 420 backend and 180 frontend tests. |
| Versioned evaluation configurations | ✅ Each result file records its configuration and commit. |

## 10. Technology Stack

| Layer | Technology | Status |
|---|---|---|
| Frontend | Next.js 16, React 19, TypeScript, Tailwind CSS 4, shadcn/ui, TanStack Query, Redux Toolkit | ✅ |
| Backend | FastAPI, Python 3.12 | ✅ |
| Authentication | Firebase Authentication | ✅ |
| Metadata | Firestore | ✅ |
| File storage | 🔄 The backend's disk for now. Firebase Storage is planned. | 🔄 |
| PDF extraction | PyMuPDF | ✅ |
| Embeddings | `BAAI/bge-small-en-v1.5` (sentence-transformers) | ✅ |
| Vector database | ChromaDB | ✅ |
| LLM orchestration | LiteLLM | ✅ |
| Free inference | 🔄 `gpt-oss-20b` on Groq. Modal is planned. | 🔄 |
| Premium inference | OpenAI API | ✅ |
| Local inference | Ollama | ✅ |
| Streaming | Server-sent events | ✅ |
| Deployment | ⏳ The frontend on a static or edge host. The backend needs persistent disk and roughly 2 GB of memory (Phase 9). | ⏳ |
| Evaluation | Custom pipeline: metrics in code, plus an LLM judge for faithfulness | ✅ |

## 11. Out of Scope

These are excluded from the initial release:

- anonymous access;
- OCR for scanned PDFs;
- automated premium subscriptions and payments;
- institutional accounts and shared courses;
- multi-agent workflows;
- fine-tuning;
- web search;
- mobile apps (the web app is responsive);
- complex learning analytics;
- unnecessary microservices.

Fine-tuning may be explored later as a separate experiment, once a reliable RAG baseline exists.

## 12. Success Metrics

**Product metrics:** registrations, active users, courses, documents, completed conversations, learning resources generated, feedback submitted, and interest in premium.
- 🟡 *Usage and feedback are recorded per user and per plan; `scripts/usage_report.py` summarises usage. There's no dashboard yet.*

**AI engineering metrics:**

| Metric | Status |
|---|---|
| Recall@K, Precision@K, MRR and nDCG | ✅ |
| Faithfulness, citation accuracy and abstention quality | ✅ |
| Cost per request | ✅ |
| Answer relevance | ⏳ |
| Time to first token and throughput | ⏳ |
| Deployment reliability | ⏳ |

**Portfolio success criteria**

| # | Criterion | Status |
|---|---|---|
| 1 | A working multi-user RAG application | ✅ |
| 2 | A deployed open-weight model | ⏳ Phase 9 |
| 3 | An OpenAI integration | 🟡 Wired, not yet evaluated |
| 4 | A shared multi-provider model-routing system | ✅ |
| 5 | A reproducible RAG evaluation dataset | ✅ |
| 6 | Documented retrieval and generation experiments | ✅ |
| 7 | Performance and cost benchmarks | 🟡 Cost and latency per call. Benchmarks come with Modal. |
| 8 | Automated tests for important AI and security components | ✅ |
| 9 | Technical documentation of architectural decisions | ✅ |
| 10 | A public demonstration and a detailed README | 🟡 The README and a demo video are ready. A hosted demo comes in Phase 9. |

## 13. Development Philosophy

Studora puts demonstrable engineering depth ahead of feature count. Every significant AI component has a clear purpose, a testable implementation and measurable results.

Another engineer should be able to understand:

- why each model was chosen;
- why each retrieval strategy was adopted;
- how answer quality is evaluated;
- how inference is deployed and monitored;
- what limitations remain;
- what the experiments taught.

**Final product direction:** build a technically credible, evaluated, multi-model RAG learning assistant first, then grow the freemium product around that foundation.
