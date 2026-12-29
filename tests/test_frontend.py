from fastapi import FastAPI
from fastapi.testclient import TestClient

from quizgecko.api.frontend import serve_frontend


def test_pages_get_the_app_but_missing_assets_are_not_found(tmp_path):
    (tmp_path / "index.html").write_text("the app")
    (tmp_path / "assets").mkdir()
    (tmp_path / "assets" / "new.js").write_text("code")
    app = FastAPI()
    serve_frontend(app, str(tmp_path))
    client = TestClient(app)

    assert client.get("/set/123/mindmap").text == "the app"
    assert client.get("/assets/new.js").text == "code"
    assert client.get("/assets/old.js").status_code == 404
    assert client.get("/api/unknown").status_code == 404
