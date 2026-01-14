# LeetCode System

Full-stack coding problem runner built with FastAPI + Next.js + Postgres + Redis + Docker Compose.

## Services
- `api` (FastAPI): CRUD and submission endpoints on port 8000.
- `runner` (Python worker): Executes submissions from Redis queue and writes verdicts back to Postgres. No host port is exposed; scale horizontally with `docker compose up --scale runner=3` (unique consumer IDs per instance).
- `web` (Next.js 16 + TypeScript): UI with problems list/detail, Monaco editor, and live verdict polling on port 3000.

## Quick start (Docker)
```bash
make up          # build + start api, runner, web
make web         # start only the web frontend
make down        # stop all services
```
Then open http://localhost:3000/problems.

## Local dev (without Docker)
```bash
cd apps/api && uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
cd apps/web && pnpm install && pnpm dev --hostname 0.0.0.0 --port 3000
```
The Next.js app proxies `/api/*` to the `api` service inside Docker; if running everything locally, point it at http://localhost:8000 via `NEXT_PUBLIC_API_BASE` or by adding a dev proxy as needed.

## Key API endpoints
- `GET /problems?page=1&limit=50` — paginated problems
- `GET /problems/{slug}?language=python` — problem detail + starter code
- `POST /problems/{slug}/submit` — `{ language: "python", code: "<solution>" }`
- `GET /submissions/{id}` — poll submission status/verdict/runtime/stdout/stderr

## Frontend notes
- Uses TanStack Query for data fetching and shadcn/ui for UI components.
- Monaco editor preloads the returned stub and submits Python code.
- Verdict panel maps codes to friendly strings and shows failing test details (expected/got/input) when available.

## Repo layout
- `apps/api` — FastAPI app, Alembic migrations, database models
- `apps/runner` — worker that runs submissions in a sandbox
- `apps/web` — Next.js app router UI (pnpm, Tailwind, shadcn/ui, React Query)
- `infra/docker-compose.yml` — service definitions
- `Makefile` — common commands
