"""Check what we send to Gemini, against a local server that stands in for it."""

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from quizgecko.core.config import settings
from quizgecko.core.llm import explain_gemini_error
from quizgecko.generation.blueprint import LearningBlueprint
from quizgecko.generation.mind_map import generate_mind_map
from quizgecko.multimodal.audio import read_audio
from quizgecko.multimodal.document import read_document
from quizgecko.multimodal.image import read_image
from quizgecko.rag.vector_store import get_embeddings

FILE = {"name": "files/abc", "uri": "https://files/abc", "mimeType": "audio/mp3"}


@pytest.fixture
def gemini(monkeypatch):
    """The requests received, and the text that the model should answer."""
    state = {"requests": [], "answer": "Some text", "finish": "STOP"}

    class Handler(BaseHTTPRequestHandler):
        def reply(self, body, headers=None):
            data = json.dumps(body).encode()
            self.send_response(200)
            for name, value in (headers or {}).items():
                self.send_header(name, value)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def handle_any(self):
            raw = self.rfile.read(int(self.headers.get("Content-Length") or 0))
            state["requests"].append((self.command, self.path, raw))
            if self.path.startswith("/upload/"):
                url = f"http://127.0.0.1:{self.server.server_port}/bytes"
                self.reply({}, {"x-goog-upload-url": url})
            elif self.path == "/bytes":
                self.reply(
                    {"file": {**FILE, "state": "ACTIVE"}},
                    {"x-goog-upload-status": "final"},
                )
            elif "mbedContent" in self.path:
                count = len(json.loads(raw).get("requests", [1]))
                self.reply({"embeddings": [{"values": [0.1, 0.2]}] * count})
            elif "generateContent" in self.path:
                content = {"role": "model", "parts": [{"text": state["answer"]}]}
                candidate = {"content": content, "finishReason": state["finish"]}
                self.reply({"candidates": [candidate]})
            else:
                self.reply({})

        do_GET = do_POST = do_DELETE = handle_any

        def log_message(self, *args):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    address = f"http://127.0.0.1:{server.server_port}"
    monkeypatch.setenv("GOOGLE_GEMINI_BASE_URL", address)
    for kind in ("text", "vision", "audio"):
        monkeypatch.setattr(settings, f"gemini_{kind}_model", "gemini-test")
    monkeypatch.setattr(settings, "gemini_embedding_model", "gemini-embedding-001")
    yield state
    server.shutdown()
    server.server_close()


def sent(gemini):
    """The body of the last generateContent request."""
    bodies = [raw for _, path, raw in gemini["requests"] if "generateContent" in path]
    return json.loads(bodies[-1])


def test_structured_output(gemini):
    gemini["answer"] = '{"title": "Plants", "topics": []}'
    mind_map = generate_mind_map(LearningBlueprint(title="T", topics=[]))
    assert 'root("Plants")' in mind_map.mermaid
    assert sent(gemini)["generationConfig"]["responseMimeType"] == "application/json"


@pytest.mark.parametrize(
    ("name", "mime"),
    [
        ("a.pdf", "application/pdf"),
        (
            "a.docx",
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        ),
        (
            "a.pptx",
            "application/vnd.openxmlformats-officedocument.presentationml.presentation",
        ),
        ("a.png", "image/png"),
    ],
)
def test_files_are_sent_with_their_type(gemini, tmp_path, name, mime):
    path = tmp_path / name
    path.write_bytes(b"data")
    content = read_image(path) if name.endswith("png") else read_document(path)
    assert content.content == "Some text"
    assert mime in json.dumps(sent(gemini))


def test_a_cut_off_document_is_refused(gemini, tmp_path):
    gemini["finish"] = "MAX_TOKENS"
    path = tmp_path / "a.pdf"
    path.write_bytes(b"data")
    with pytest.raises(ValueError, match="too long"):
        read_document(path)


def test_plain_text_needs_no_model(gemini, tmp_path):
    path = tmp_path / "notes.txt"
    path.write_text("Café notes", encoding="utf-8")
    assert read_document(path).content == "Café notes"
    assert gemini["requests"] == []


def test_audio_is_uploaded_transcribed_and_deleted(gemini, tmp_path):
    gemini["answer"] = '{"segments": [{"start": 0, "end": 30, "text": "Hello."}]}'
    path = tmp_path / "talk é.mp3"
    path.write_bytes(b"sound")
    assert read_audio(path).content == "[0s-30s] Hello."
    assert "https://files/abc" in json.dumps(sent(gemini))
    method, url, _ = gemini["requests"][-1]
    assert method == "DELETE" and url.endswith("files/abc")


def test_each_text_gets_its_own_embedding(gemini):
    assert len(get_embeddings().embed_documents(["one", "two", "three"])) == 3


def test_errors_are_explained():
    assert explain_gemini_error(Exception("429 RESOURCE_EXHAUSTED"))[0] == 429
    assert explain_gemini_error(Exception("400 API key not valid"))[0] == 503
    assert explain_gemini_error(Exception("500 INTERNAL"))[0] == 502
