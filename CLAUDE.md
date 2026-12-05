# CLAUDE.md

## Project

- **What it does:** Studora, a RAG learning assistant. Users upload text PDFs into courses, chat with cited answers, and generate outlines, flashcards and quizzes. Free tier: open-weight model served on Modal. Premium: OpenAI.
- **Specs:** `docs/PRD.pdf` (v4.0) and `docs/Tech_Spec.pdf` (v2.0).
- **Success metric:** retrieval and answer evals in `backend/evaluation/`. Targets get set after the first baseline run.
- **Run tests:** `cd backend && uv run pytest`

## Collaboration mode

- I run every command myself. Give me the exact command and the output to expect.
- Don't edit project files. Write the code in chat with an explanation; I type it in. Then review what I typed.
- Small steps: one file or function at a time, each with a test.

## Conventions

Follow my Playbook: `~/Desktop/Dev/AI Engineering/LLM_Engineering_Guide/09_Engineering_Playbook.md`.
