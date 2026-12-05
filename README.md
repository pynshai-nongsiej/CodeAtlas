# CodeAtlas

CodeAtlas is a full-stack codebase intelligence platform that parses repositories once using Tree-sitter and exposes structural insights—files, symbols, dependency and call graphs, architecture layers, API endpoints, database models, change impact analysis, search, and an optional grounded AI assistant.

## Architecture

- **Backend (`backend/`)**: FastAPI, SQLAlchemy, Alembic, NetworkX, and Tree-sitter grammars for 10 languages (`python`, `javascript`, `typescript`, `java`, `c`, `cpp`, `go`, `php`, `rust`, `csharp`), backed by SQLite by default (`sqlite:///./data/codeatlas.db`) with optional Redis worker support.
- **Frontend (`frontend/`)**: React 19, TypeScript, Vite, Tailwind CSS, TanStack React Query, React Router, and `@xyflow/react` for interactive graph exploration.

## Getting Started

### Prerequisites

- Python 3.11+ (tested on Python 3.13)
- Node.js 18+ and npm
- `git` (for cloning repositories via Git URL)

### Backend Setup

```bash
cd backend
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

Database tables are initialized automatically on startup, and Alembic migrations live in `backend/alembic/`. Interactive API docs are served at `http://localhost:8000/api/docs`.

### Frontend Setup

```bash
cd frontend
npm install
npm run dev
```

The Vite dev server runs on `http://localhost:5173` and proxies `/api` requests to `http://127.0.0.1:8000`.

### Production Build

Building the frontend (`npm run build` inside `frontend/`) outputs static assets to `frontend/dist/`, which the FastAPI backend automatically detects and serves at `/` when present.

## Configuration

Settings are loaded from environment variables or `.env` via `pydantic-settings` (`backend/app/core/config.py`):

- `DATABASE_URL` — SQLAlchemy database URL (default: `sqlite:///./data/codeatlas.db`)
- `DATA_DIR` — Local directory for uploaded archives and cloned repositories (default: `./data`)
- `AI_PROVIDER` / `EMBEDDING_PROVIDER` — Optional `none` (default), `ollama`, or `openai`
- `AI_MODEL`, `AI_BASE_URL`, `AI_API_KEY` — Optional LLM configuration (can also be updated from the Settings UI)
- `USE_REDIS_QUEUE` / `REDIS_URL` — Optional Redis background queue (disabled by default; uses local worker threads)

## Running Tests & Checks

### Backend

```bash
cd backend
.venv/bin/pytest -v
```

### Frontend

```bash
cd frontend
npm run lint
npm test
npm run build
```
