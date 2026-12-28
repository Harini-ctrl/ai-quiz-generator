import pytest
from langchain_core.documents import Document

from quizgecko.generation.material import limit_chunks
from quizgecko.generation.quiz import QuizQuestion
from quizgecko.ingestion.chunker import chunk_content
from quizgecko.multimodal.structured import ExtractedContent


def question(**changes):
    fields = {
        "question": "?",
        "options": ["a", "b", "c", "d"],
        "correct_answer": "a",
        "explanation": "",
        "source_ids": [],
    }
    return QuizQuestion(**{**fields, **changes})


def test_a_valid_question_is_accepted():
    assert question().correct_answer == "a"


@pytest.mark.parametrize(
    "changes",
    [
        {"options": ["a", "b", "c"]},
        {"options": ["a", "a", "b", "c"]},
        {"correct_answer": "z"},
    ],
)
def test_a_bad_question_is_refused(changes):
    with pytest.raises(ValueError):
        question(**changes)


def test_audio_times_move_from_the_text_to_the_metadata():
    item = ExtractedContent(
        source_type="audio",
        title="talk",
        content="[0s-30s] Hello. [30s-59s] Goodbye.",
        metadata={"filename": "talk.mp3"},
    )
    first, again = chunk_content(item), chunk_content(item)
    assert first[0].page_content == "Hello. Goodbye."
    assert (first[0].metadata["start_time"], first[0].metadata["end_time"]) == (0, 59)
    assert first[0].id == again[0].id  # re-indexing overwrites


def test_long_material_is_sampled_and_empty_material_refused():
    chunks = [Document(page_content="x" * 10) for _ in range(10)]
    assert len(limit_chunks(chunks, max_chars=50)) == 5
    with pytest.raises(ValueError):
        limit_chunks([])
