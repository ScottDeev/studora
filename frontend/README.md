# Studora frontend

Next.js 16 (App Router) · Tailwind 4 · shadcn/ui · TanStack Query · Redux Toolkit.

Server state lives in TanStack Query; client-only UI state lives in Redux.

## Setup

```bash
corepack enable pnpm
pnpm install
cp .env.example .env.local   # fill in the values
pnpm dev                     # http://localhost:3000
```

## Scripts

| Command          | What it does                      |
| ---------------- | --------------------------------- |
| `pnpm dev`       | Dev server                        |
| `pnpm build`     | Production build                  |
| `pnpm lint`      | ESLint                            |
| `pnpm typecheck` | `tsc --noEmit`                    |
| `pnpm test`      | Vitest (jsdom), once              |
| `pnpm format`    | Prettier with the Tailwind plugin |
