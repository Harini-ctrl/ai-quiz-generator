from langchain_core.documents import Document
from langchain_core.runnables import RunnableLambda

from quizgecko.rag import answer
from quizgecko.rag.answer import DraftAnswer, answer_question, find_quote

TEXT = "Plants use light. **Oxygen** is released\ninto the air. Glucose is stored."


def test_a_quote_is_found_as_it_stands_in_the_text_or_dropped():
    found = "Oxygen** is released\ninto the air"
    assert find_quote(TEXT, "Oxygen is released into the air.") == found
    assert find_quote(TEXT, "Nitrogen is released into the air.") is None
    assert find_quote(TEXT, "...") is None


def test_sources_come_from_real_blocks_and_carry_the_quote(monkeypatch):
    metadata = {"source_id": "s", "filename": "bio.pdf", "chunk_id": "c"}
    chunks = [
        Document(page_content="Something else.", metadata=metadata),
        Document(page_content=TEXT, metadata=metadata),
    ]
    used = [
        {"number": 2, "quote": "Glucose is stored."},
        {"number": 9, "quote": "Invented."},
    ]
    draft = DraftAnswer(answer="Glucose", used_blocks=used)
    monkeypatch.setattr(answer, "retrieve", lambda *args, **options: chunks)
    monkeypatch.setattr(
        answer, "get_structured_model", lambda schema: RunnableLambda(lambda _: draft)
    )

    result = answer_question("What is stored?", "w")

    assert [(s.text, s.quote) for s in result.sources] == [(TEXT, "Glucose is stored")]
