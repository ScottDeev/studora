# Studora


https://github.com/user-attachments/assets/991df63c-3494-4110-8a5d-b6e750a56127


**A study assistant that answers only from your own course PDFs, and shows where each answer came from.**

Upload your lecture notes or textbook chapters into a course. Then ask questions, and get answers with numbered citations that open the exact passage. You can also generate quizzes, flashcards and outlines from the same material. When the answer isn't in your documents, Studora says so instead of guessing.

It's a portfolio project in AI engineering: a retrieval-augmented generation (RAG) system that comes with its own evaluations, plus the product around it (sign-in, plans, limits, usage costs, feedback).

> **Not hosted yet.** The backend keeps its search index on disk and runs the embedding model in-process, so free serverless hosting doesn't fit. Until it's deployed, this README gets it running on your machine in about 10 minutes, with one free API key.

---

## What it does

- **Courses and PDFs.** Create a course and drop in PDFs. They're read, split into passages and indexed in the background, with live progress.
- **Cited answers.** Answers stream in word by word. Each claim carries a `[1]`-style citation; hover for a preview, or click to open the passage and page in a side panel.
- **Honest when it doesn't know.** Off-topic or unanswerable questions get "I couldn't find this in your documents". If it then adds general knowledge, that part is clearly labelled.
- **Follow-up questions.** "What about their membrane?" is rewritten into a standalone question before searching, so conversations work.
- **Study tools:**
  - **Quizzes:** multiple choice with instant feedback, an explanation and a cited source for each question.
  - **Flashcards:** flip to reveal, then a review round for the cards you didn't know.
  - **Outlines:** topics, subtopics and key concepts. Outlines are saved, and flagged when the course has changed.

  Each can cover the whole course or a topic you name.
- **Free and premium plans.** The server picks each plan's model; the browser can't. Free users have daily limits. Every model call is recorded with its tokens, latency and estimated cost.
- **Product feedback.** Studora asks once, after three conversations, and never again.

## Engineering highlights

- **Measured, not guessed.** Retrieval and answer quality are scored against a 27-question dataset written for one textbook chapter, and every change is logged in [EXPERIMENTS.md](backend/evaluation/EXPERIMENTS.md). Highlights:
  - **Retrieval:** Recall@5 is 0.88: on average, 88% of a question's evidence is in the top 5 passages searched.
  - **Abstaining:** all 3 unanswerable questions were correctly declined.
  - **The judge:** a larger model scores answer faithfulness, and agreed with all 12 cases in its own calibration set.
- **Model output is never edited.** Citations are checked against the passages actually retrieved; invalid ones are flagged next to the stored answer, not silently removed. That way the evals measure the model, not a cleanup step.
- **Checked structured output for study tools.** The model fills a schema, then code checks every item: four distinct options, a correct answer in range, and every citation pointing to a passage it was given. Flawed items are dropped, never repaired, and one extra call replaces them.
- **Server-side trust.** The plan comes from the database on every request, never from the token or the browser. Every course, document and conversation is scoped to its owner; someone else's returns 404, so you can't even tell it exists.
- **Tested.** About 420 backend tests. Storage tests run against both an in-memory store and the Firestore emulator, so the two must behave the same. About 180 frontend tests, including axe accessibility checks.

## Tech stack

| Layer | Tools |
|---|---|
| Frontend | Next.js 16, React 19, TypeScript, Tailwind 4, shadcn/ui, TanStack Query, Redux Toolkit, Vitest, MSW, axe |
| Backend | FastAPI, Pydantic, LiteLLM, ChromaDB, sentence-transformers (`BAAI/bge-small-en-v1.5`), PyMuPDF, pytest |
| Models | `gpt-oss-20b` on Groq (default, evaluated), `gpt-oss-120b` as the eval judge; any LiteLLM provider works |
| Data and auth | Firebase Authentication and Firestore, or an in-memory store and demo sign-in for local runs |

## How it works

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

---

## Run it locally

You need:

- **Python 3.12+** and **[uv](https://docs.astral.sh/uv/getting-started/installation/)**
- **Node.js 20.9+** and **pnpm** (`corepack enable pnpm` sets it up)
- **A free [Groq API key](https://console.groq.com/keys).** It's your own key, in your own `.env`; nothing in this repo contains one. To avoid keys entirely, see [Choosing a model](#choosing-a-model).

No Firebase project is needed. Local **demo mode** gives you a "Continue as demo user" button, and data is kept in memory. For real accounts and data that survives restarts, see [Optional: real sign-in and storage with Firebase](#optional-real-sign-in-and-storage-with-firebase).

### 1. Backend

```bash
git clone https://github.com/ScottDeev/studora.git
cd studora/backend
uv sync                      # installs Python and the dependencies
cp .env.example .env         # then open .env and paste your key after GROQ_API_KEY=
uv run fastapi dev app/main.py
```

It's ready when you see `Application startup complete` on <http://localhost:8000>. Interactive API docs are at <http://localhost:8000/docs>.

The first upload or question downloads the embedding model (about 130 MB), so that one takes a little longer.

### 2. Frontend

In a second terminal:

```bash
cd studora/frontend
corepack enable pnpm
pnpm install
cp .env.example .env.local   # demo mode is already on; nothing to fill in
pnpm dev
```

Open <http://localhost:3000>, click **Get started**, then **Continue as demo user**.

### 3. Try it

1. **Create a course and upload a PDF.** Any text-based PDF works; scanned images have no text to read. For the document the evaluations use, download [OpenStax Biology 2e](https://openstax.org/details/books/biology-2e) (free, CC BY 4.0) and upload Chapter 4, "Cell Structure".
2. **Ask a question and check the sources.** Try "What do mitochondria do?", hover the `[1]`, and click it to open the passage.
3. **Ask something the course doesn't cover,** like "Who won the 1998 World Cup?". You should get the not-found reply.
4. **Ask a follow-up** that only makes sense in context, like "Where are they found?".
5. **Make a quiz, a deck of flashcards and an outline** from the tabs at the top of the course.

The free plan allows 30 questions, 10 study sets and 10 uploads a day. To raise them, set for example `FREE_DAILY_STUDY_SETS=100` in `backend/.env` and restart the backend.

---

## Choosing a model

Studora talks to models through [LiteLLM](https://docs.litellm.ai/docs/providers), so switching is a change to `backend/.env` followed by a backend restart.

| Option | Set in `backend/.env` | Notes |
|---|---|---|
| **Default: what it was built and evaluated with** | `LLM_MODEL=groq/openai/gpt-oss-20b`<br>`LLM_REASONING_EFFORT=low`<br>`GROQ_API_KEY=...` | Fast, and free to try. All the numbers above come from this model. Its one known weakness: it sometimes leaves out citations even when told to cite every sentence. |
| **Recommended for better answers** | `LLM_MODEL=groq/openai/gpt-oss-120b`<br>`LLM_REASONING_EFFORT=low` | The same Groq key. It's the larger model Studora uses as its evaluation judge; expect more reliable citations and study tools. Remove or update the two `LLM_*_PRICE_PER_MILLION` lines so cost estimates use its price. |
| **OpenAI** | `LLM_MODEL=openai/<model>`<br>`OPENAI_API_KEY=...` | Any current model from [OpenAI's model list](https://platform.openai.com/docs/models). Remove `LLM_REASONING_EFFORT` unless it's a reasoning model. Pay-per-use. |
| **No key at all** | `LLM_MODEL=ollama_chat/<model>` | Runs on your machine with [Ollama](https://ollama.com). Not evaluated. Small local models answer, but often fail the quiz and flashcard checks. Remove `LLM_REASONING_EFFORT`. |

To check that a model works before opening the app: `cd backend && uv run python -m scripts.llm_smoke`

`PREMIUM_LLM_MODEL` sets a separate model for premium users. Demo mode signs you in as a free user, so in demo mode `LLM_MODEL` is the one that matters.

## Optional: real sign-in and storage with Firebase

Demo mode is the quickest way in. To run Studora as it's built to run, with real accounts (email and Google sign-in) and data that survives restarts, use your own Firebase project. Its free Spark plan is enough, and it takes about 10 minutes.

1. **Create a project** in the [Firebase console](https://console.firebase.google.com/).
2. **Turn on sign-in:** Build → Authentication → Sign-in method. Enable **Email/Password** and, if you want it, **Google**. `localhost` is already an authorised domain.
3. **Create the database:** Build → Firestore Database → Create database (production mode). Studora's queries need no extra indexes.
4. **Register a web app:** Project settings → General → Your apps → Web. Copy its config into `frontend/.env.local`, and turn demo mode off:
   ```
   NEXT_PUBLIC_DEMO_MODE=false
   NEXT_PUBLIC_FIREBASE_API_KEY=...
   NEXT_PUBLIC_FIREBASE_AUTH_DOMAIN=...
   NEXT_PUBLIC_FIREBASE_PROJECT_ID=...
   NEXT_PUBLIC_FIREBASE_STORAGE_BUCKET=...
   NEXT_PUBLIC_FIREBASE_MESSAGING_SENDER_ID=...
   NEXT_PUBLIC_FIREBASE_APP_ID=...
   ```
   These values are public by design: they identify the project, while sign-in and the API protect the data.
5. **Give the backend a service account:** Project settings → Service accounts → Generate new private key.
   - **Save the key outside the repo,** for example `~/.config/studora/firebase-admin.json`, and run `chmod 600` on it.
   - **Never commit it:** it gives full access to your project.
6. **Point the backend at Firebase** in `backend/.env`:
   ```
   AUTH_MODE=firebase
   DATA_BACKEND=firestore
   FIREBASE_PROJECT_ID=<your project id>
   FIREBASE_CREDENTIALS_PATH=/absolute/path/to/firebase-admin.json
   ```
7. **Optional: deploy the security rules.** They're in [firestore.rules](firestore.rules), and they deny all direct client access, because only the backend reads and writes. Run `firebase deploy --only firestore:rules --project <your project id>`.
8. **Restart both servers,** then create an account on the sign-up page.

The backend checks these settings when it starts, and stops with a clear message if something is missing. To try the premium plan, move your account to premium:

```bash
cd backend && uv run python -m scripts.set_tier you@example.com premium
```

It applies from your next request. Set `PREMIUM_LLM_MODEL` if you want premium users to get a different model.

---

## Running the tests

```bash
cd backend && uv run pytest     # Firestore tests are skipped unless the emulator is running
cd frontend && pnpm test        # also: pnpm typecheck, pnpm lint, pnpm build
```

To run the Firestore tests too, start the emulator first. It needs Java 21 and the Firebase CLI:

```bash
firebase emulators:start --only firestore --project demo-studora
```

The `demo-` project name keeps the emulator from ever reaching a real Firebase project.

## Running the evaluations

The evaluations use OpenStax Biology 2e, Chapter 4. [The dataset notes](backend/evaluation/datasets/README.md) show how to cut that chapter from the book PDF. From `backend/`:

```bash
uv run python -m scripts.run_eval evaluation/datasets/bio_ch4_v0.jsonl bio_ch4_cells.pdf             # retrieval
uv run python -m scripts.run_generation_eval evaluation/datasets/bio_ch4_v0.jsonl bio_ch4_cells.pdf  # answers, judged
uv run python -m scripts.plot_results                                                                # charts
```

Results are saved to [backend/evaluation/results/](backend/evaluation/results/). Each experiment, and what it changed, is in [EXPERIMENTS.md](backend/evaluation/EXPERIMENTS.md).

![Retrieval metrics](backend/evaluation/figures/retrieval_metrics.png)

## Project layout

```
backend/
  app/api/          HTTP endpoints: chat, courses, documents, conversations, learning tools, feedback
  app/rag/          extraction, chunking, embeddings, vector store, search, prompts, answering
  app/learning/     quiz, flashcard and outline generation with their checks
  app/llm/          LiteLLM client and per-plan model routing
  app/repositories/ storage, each with an in-memory and a Firestore version
  evaluation/       datasets, results, figures and the experiment log
  scripts/          evals, usage report, plan changes, smoke tests
frontend/
  app/              Next.js routes
  components/       chat, documents, quiz, flashcards, outline, feedback
  lib/ hooks/       API client, auth (Firebase or demo), state
docs/               product requirements and technical spec
```

## Known limitations

- **Not deployed yet**, for the hosting reasons above. Deployment and serving an open-weight model on Modal are next.
- **Demo mode keeps data in memory.** Restarting the backend clears your courses and chats. For persistent storage, use [Firebase](#optional-real-sign-in-and-storage-with-firebase).
- **One process does everything.** PDF processing runs inside the API process, so a restart during processing can interrupt it.
- **Outlines of whole courses are sampled.** They're built from passages spread across the course, so they show the main ideas, not every section.
- **Small evaluation set.** 27 questions on one chapter. Differences under about 0.08 are treated as noise.

## Troubleshooting

| Symptom | Fix |
|---|---|
| The login page shows email and Google sign-in, not the demo button | `frontend/.env.local` is missing `NEXT_PUBLIC_DEMO_MODE=true`. Add it and restart `pnpm dev`. |
| You're sent back to the sign-in page right after "Continue as demo user" | The backend rejected the demo token: it isn't in dev auth mode. Set `AUTH_MODE=dev` in `backend/.env` and restart it. |
| Every answer fails, or `uv run python -m scripts.llm_smoke` errors | Check the key for your `LLM_MODEL`'s provider in `backend/.env`. |
| The frontend can't reach the API | Is the backend running on port 8000? `NEXT_PUBLIC_API_URL` must be `http://localhost:8000/api/v1`. |
| Uploads stay at "Processing" for a long time | The first upload downloads the embedding model. Watch the backend terminal. |
