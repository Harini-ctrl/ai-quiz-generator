from google import genai
from langchain_core.output_parsers import StrOutputParser
from langchain_google_genai import ChatGoogleGenerativeAI
from pydantic import BaseModel

from quizgecko.core.config import settings

TEXT_OUTPUT = StrOutputParser()


def get_structured_model(schema: type[BaseModel]):
    """Return the text model, set up to answer with a validated `schema` object."""
    model = require_model(settings.gemini_text_model, "GEMINI_TEXT_MODEL")
    return get_chat_model(model).with_structured_output(schema, method="json_schema")


def get_chat_model(model: str) -> ChatGoogleGenerativeAI:
    """Return a LangChain chat model that talks to the Gemini API."""
    return ChatGoogleGenerativeAI(model=model, google_api_key=require_api_key())


def get_gemini_client() -> genai.Client:
    """Return Google's own client (for uploading and transcribing audio)."""
    return genai.Client(api_key=require_api_key())


def require_api_key() -> str:
    key = settings.gemini_api_key.strip()
    if not key:
        raise ValueError("GEMINI_API_KEY is not set. Add it to your .env file.")
    return key


def require_model(model: str | None, variable: str) -> str:
    """Return the configured model ID, or explain which variable to set."""
    if not model or not model.strip():
        raise ValueError(f"{variable} is not set. Add a model ID to your .env file.")
    return model.strip()


def explain_gemini_error(error: Exception) -> tuple[int, str]:
    """An HTTP status and a message for the user. The details stay in the log."""
    text = str(error)
    if "RESOURCE_EXHAUSTED" in text or "429" in text:
        return 429, "The Gemini usage limit was reached. Wait a minute and try again."
    if "API_KEY_INVALID" in text or "API key not valid" in text:
        return 503, "Gemini refused the API key. Check GEMINI_API_KEY in .env."
    return 502, "Gemini could not answer. Try again."
