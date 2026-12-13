# CLAUDE.md

## Project

- **What it does:** Studora, a RAG learning assistant. Users upload text PDFs into courses, chat with cited answers, and generate outlines, flashcards and quizzes. Free and premium plans, each routed to its own model.
- **Specs:** [docs/PRD.md](docs/PRD.md) and [docs/TECH_SPEC.md](docs/TECH_SPEC.md). Each requirement is marked Done, Partial, Changed or Planned. Update the status when a change lands.
- **Decisions:** [docs/decisions/](docs/decisions/). Experiments and their results: [backend/evaluation/EXPERIMENTS.md](backend/evaluation/EXPERIMENTS.md).
- **Success metric:** the retrieval and answer evals in `backend/evaluation/`. A change that affects answers is judged by a run, not by eye.

## Collaboration mode (since 2026-12-12)

- **Claude writes the code**, backend and frontend, directly in the repo. It tests the backend in a scratch copy first, then copies over only the changed files.
- **Then it explains the change file by file:** what changed and why, plus any trade-offs or deviations from the plan.
- **The developer runs every command:** servers, test suites, git and anything touching real services. Each change comes with the exact commands and the output to expect.
- **Small steps:** one feature at a time, each with tests, and one commit per backend change and per frontend change.
- **Never:** run git, start the developer's servers, read or paste secrets (`.env` values, API keys, the Firebase service-account key), or let tests reach real Firebase.

## Commands

- **Backend tests:** `cd backend && uv run pytest`. The Firestore tests also need the emulator: `firebase emulators:start --only firestore --project demo-studora` (Java 21).
- **Frontend:** `cd frontend && pnpm test`, `pnpm typecheck`, `pnpm lint`, `pnpm build`.
- **Run locally:** `uv run fastapi dev app/main.py` in `backend/`, then `pnpm dev` in `frontend/`. Demo mode (`NEXT_PUBLIC_DEMO_MODE=true`) needs no Firebase.

## Conventions

- **Commits:** Conventional Commits, `type(scope): summary`.
- **Model output is stored exactly as written:** flag problems next to it, never patch it.
- **Every endpoint is owner-scoped:** another user's resource returns 404. The plan always comes from storage, never from the client.
- **Follow the Playbook:** `~/Desktop/Dev/AI Engineering/LLM_Engineering_Guide/09_Engineering_Playbook.md`.
