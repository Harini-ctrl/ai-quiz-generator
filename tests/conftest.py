"""Tests never use real keys or services: set before quizgecko.core.config loads."""

import os

os.environ.update(
    GEMINI_API_KEY="test",
    TAVILY_API_KEY="",
    LANGFUSE_PUBLIC_KEY="",
    LANGFUSE_SECRET_KEY="",
    DATABASE_URL="postgresql://test:test@127.0.0.1:1/test",
    QDRANT_URL="http://127.0.0.1:1",
    REDIS_URL="redis://127.0.0.1:1/0",
    S3_ENDPOINT_URL="http://127.0.0.1:1",
)
