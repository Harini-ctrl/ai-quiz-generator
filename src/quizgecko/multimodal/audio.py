import time
from pathlib import Path

from google.genai import types
from langchain_core.prompts import ChatPromptTemplate
from pydantic import BaseModel

from quizgecko.core.config import settings
from quizgecko.core.llm import (
    TEXT_OUTPUT,
    get_chat_model,
    get_gemini_client,
    require_model,
)
from quizgecko.multimodal.structured import ExtractedContent

# extension -> media type
AUDIO_TYPES = {
    ".wav": "audio/wav",
    ".mp3": "audio/mp3",
    ".flac": "audio/flac",
    ".m4a": "audio/m4a",
    ".ogg": "audio/ogg",
    ".webm": "audio/webm",
    ".aac": "audio/aac",
}
AUDIO_EXTENSIONS = set(AUDIO_TYPES)
MAX_AUDIO_BYTES = 25 * 1024 * 1024
UPLOAD_WAIT_SECONDS = 60

TRANSCRIBE_PROMPT = (
    "Transcribe the speech in this audio word for word, in its own language. Split it "
    "into segments of about 30 seconds, with start and end times in whole seconds from "
    "the beginning. If there is no speech, return no segments."
)

SUMMARY_PROMPT = ChatPromptTemplate.from_messages(
    [
        (
            "system",
            "Summarize the transcript in a few short bullet points. Use only what it says.",
        ),
        ("human", "{transcript}"),
    ]
)


class Segment(BaseModel):
    start: int
    end: int
    text: str


class Transcript(BaseModel):
    segments: list[Segment]


def read_audio(path: str | Path) -> ExtractedContent:
    """Transcribe an audio file. Each segment starts with its times: [0s-30s] ..."""
    path = Path(path)
    if path.suffix.lower() not in AUDIO_TYPES:
        raise ValueError(f"Unsupported audio type: {path.suffix or path.name}")
    if not path.is_file():
        raise FileNotFoundError(f"Audio file not found: {path}")
    if path.stat().st_size > MAX_AUDIO_BYTES:
        raise ValueError(f"{path.name} is over 25 MB. Split or compress it first.")
    model = require_model(settings.gemini_audio_model, "GEMINI_AUDIO_MODEL")

    transcript = _transcribe(path, model)
    lines = []
    for segment in transcript.segments:
        if segment.text.strip():
            lines.append(f"[{segment.start}s-{segment.end}s] {segment.text.strip()}")
    if not lines:
        raise ValueError("The transcription came back empty. Does the file have speech?")

    return ExtractedContent(
        source_type="audio",
        title=path.stem,
        content=" ".join(lines),  # a segment can end in the middle of a sentence
        metadata={"filename": path.name, "extraction_method": "transcription"},
    )


def _transcribe(path: Path, model: str) -> Transcript:
    """Upload the file, because audio can be too big to send inside a request."""
    client = get_gemini_client()
    with path.open("rb") as audio:  # a file object: the name may not be plain ASCII
        file = client.files.upload(
            file=audio, config={"mime_type": AUDIO_TYPES[path.suffix.lower()]}
        )
    try:
        deadline = time.monotonic() + UPLOAD_WAIT_SECONDS
        while file.state == types.FileState.PROCESSING and time.monotonic() < deadline:
            time.sleep(1)
            file = client.files.get(name=file.name)
        if file.state != types.FileState.ACTIVE:
            raise ValueError(f"Gemini could not process {path.name}.")
        response = client.models.generate_content(
            model=model,
            contents=[file, TRANSCRIBE_PROMPT],
            config={
                "response_mime_type": "application/json",
                "response_schema": Transcript,
            },
        )
    finally:
        client.files.delete(name=file.name)

    candidates = response.candidates or []
    if candidates and candidates[0].finish_reason == types.FinishReason.MAX_TOKENS:
        raise ValueError(f"{path.name} is too long to transcribe at once. Split it.")
    if not isinstance(response.parsed, Transcript):
        raise ValueError(f"Gemini returned no usable transcript for {path.name}.")
    return response.parsed


def summarize_audio(path: str | Path) -> str:
    """Transcribe an audio file, then summarize it with a text model."""
    # Checked first, so a missing setting fails before we pay for transcription.
    model = require_model(settings.gemini_text_model, "GEMINI_TEXT_MODEL")

    transcript = read_audio(path).content
    chain = SUMMARY_PROMPT | get_chat_model(model) | TEXT_OUTPUT
    return chain.invoke({"transcript": transcript})
