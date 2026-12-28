# AI Quiz Generator

Turn learning material into quizzes, mind maps and a chat tutor that cites its sources.

**Live demo:** <https://ai-quiz-generator-production-aaae67ff.up.railway.app> (the first visit can be slow while the app wakes up)

## Features

- **Add material:** PDF, Word, PowerPoint, text, images, audio or a web link.
- **Quiz:** multiple-choice questions at three difficulty levels, checked against the material by a second model call.
- **Mind map:** a Mermaid diagram of the main topics.
- **Chat:** answers from your material only, with the passages used.
- **Progress:** streaks, XP and daily goals, kept in the browser.

## Built with

| Part | Technology |
|---|---|
| Frontend | React, TypeScript, Vite |
| API | FastAPI, Python 3.14 |
| AI | LangChain and LangGraph, with Google Gemini models |
| Data | PostgreSQL, Qdrant (vectors), MinIO/S3 (files), Redis (chat memory) |
| Optional | Tavily (web links), Langfuse (tracing) |

## Run it locally

You need [uv](https://docs.astral.sh/uv/), Node.js 22 or later, Docker, and a [Google Gemini API key](https://aistudio.google.com/apikey). The free tier has usage limits, and Google may use free-tier content to improve its products, so do not upload confidential material.

1. Copy the settings file and set `GEMINI_API_KEY` in it:

   ```bash
   cp .env.example .env
   ```

2. Start the databases and the API:

   ```bash
   docker compose up -d
   uv sync
   uv run uvicorn quizgecko.api.main:app --reload
   ```

3. In a second terminal, start the frontend:

   ```bash
   cd frontend
   npm install
   npm run dev
   ```

Open <http://localhost:5180>. The API documentation is at <http://localhost:8000/docs>.

Without Docker, point the service settings in `.env` at hosted PostgreSQL, Qdrant, S3-compatible storage and Redis.

## Test

The tests need no API keys or running services.

```bash
uv run pytest
```

## Project layout

```text
src/quizgecko/
  api/          FastAPI routes
  agents/       LangGraph workflow that creates and reviews artifacts
  generation/   blueprint, quiz and mind map prompts
  ingestion/    splitting and indexing material
  multimodal/   reading documents, images, audio and web pages
  rag/          search, answers and chat memory
  db/           PostgreSQL schema and queries
frontend/       React app
examples/       scripts that run one step at a time
tests/          automated tests
```

## Deploy

The `Dockerfile` builds the frontend and serves it from the API, and `railway.json` configures Railway. Set the variables from `.env.example` on the host.

There are no user accounts. Each study set is opened by a token stored in the browser, so clearing browser data loses access to it. Add sign-in and usage limits before opening the app to the public, because every upload and question uses your Gemini quota.

## Author

Harini Srutakeerti
