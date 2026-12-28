import logging
import time
from contextlib import asynccontextmanager

import psycopg
from botocore.exceptions import BotoCoreError, ClientError
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from google.genai.errors import APIError
from langchain_core.exceptions import OutputParserException
from langchain_google_genai.embeddings import GoogleGenerativeAIError

from quizgecko.api.routes import workspaces, sources, chat, generate, quizzes, mind_maps
from quizgecko.db.connection import create_tables
from quizgecko.generation.quiz import InvalidArtifactError

from quizgecko.api.frontend import serve_frontend
from quizgecko.core.config import settings
from quizgecko.core.llm import explain_gemini_error

# Show our own INFO messages; other libraries stay at warnings only.
logging.basicConfig(
    format="%(asctime)s %(levelname)-7s %(name)s | %(message)s", datefmt="%H:%M:%S"
)
logging.getLogger("quizgecko").setLevel(logging.INFO)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Runs once when the server starts, before the first request."""
    create_tables()
    logger.info("Database tables are ready")
    yield


app = FastAPI(title="QuizGecko", lifespan=lifespan)

for module in (workspaces, sources, chat, generate, quizzes, mind_maps):
    app.include_router(module.router)

@app.middleware("http")
async def log_request(request: Request, call_next):
    """Mark where each request starts and ends in the log."""
    start = time.perf_counter()
    logger.info("--> %s %s", request.method, request.url.path)
    response = await call_next(request)
    seconds = time.perf_counter() - start
    logger.info("<-- %s in %.2fs", response.status_code, seconds)
    return response


@app.get("/api/health", tags=["Health"])
def health() -> dict[str, str]:
    """The API is running. This does not check the databases."""
    return {"status": "ok"}

# Must stay the last route: it answers every GET that nothing above matched.
# Without a built frontend (local development) it adds nothing; Vite serves the app.
serve_frontend(app, settings.frontend_dir)

# --- errors: a clear message for the client, the details in the server log ------


def error_response(status: int, message: str) -> JSONResponse:
    return JSONResponse(status_code=status, content={"detail": message})


# Both are kinds of ValueError, so they need handlers of their own.
@app.exception_handler(InvalidArtifactError)
@app.exception_handler(OutputParserException)
def bad_model_answer(request: Request, error: Exception) -> JSONResponse:
    logger.warning("Unusable model answer: %s", error)
    return error_response(502, "The model's answer was not usable. Try again.")


@app.exception_handler(GoogleGenerativeAIError)
@app.exception_handler(APIError)
def gemini_failed(request: Request, error: Exception) -> JSONResponse:
    logger.error("Gemini error: %s", error)
    return error_response(*explain_gemini_error(error))


@app.exception_handler(ValueError)
def bad_input(request: Request, error: ValueError) -> JSONResponse:
    """The readers and generators raise ValueError with a message for the user."""
    return error_response(400, str(error))


@app.exception_handler(psycopg.OperationalError)
@app.exception_handler(BotoCoreError)
@app.exception_handler(ClientError)
def storage_down(request: Request, error: Exception) -> JSONResponse:
    logger.error("Database or storage error: %s", error)
    return error_response(503, "The database or file storage is not available.")


@app.exception_handler(Exception)
def unexpected(request: Request, error: Exception) -> JSONResponse:
    """Model providers and Qdrant fail in many ways. The server logs the trace."""
    return error_response(502, "A service the app depends on failed. Try again.")
