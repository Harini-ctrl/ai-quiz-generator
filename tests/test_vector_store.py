from langchain_core.documents import Document
from langchain_core.embeddings import DeterministicFakeEmbedding
from qdrant_client import QdrantClient

from quizgecko.rag.retriever import get_workspace_chunks
from quizgecko.rag.vector_store import delete_vectors, get_vector_store, replace_source


def add(store, workspace, source, number):
    id = f"00000000-0000-0000-0000-{number:012d}"
    metadata = {"workspace_id": workspace, "source_id": source}
    document = Document(id=id, page_content=f"text {number}", metadata=metadata)
    replace_source(store, [document], workspace, source)


def texts(store, workspace):
    return {chunk.page_content for chunk in get_workspace_chunks(workspace, store)}


def test_replace_and_delete_stay_inside_their_workspace():
    client = QdrantClient(":memory:")
    store = get_vector_store(client, DeterministicFakeEmbedding(size=8))
    add(store, "a", "one", 1)
    add(store, "a", "two", 2)
    add(store, "b", "one", 3)

    add(store, "a", "one", 4)  # a new version replaces the old chunks
    assert texts(store, "a") == {"text 2", "text 4"}

    delete_vectors(client, "a", "two")
    assert texts(store, "a") == {"text 4"}

    delete_vectors(client, "a")
    assert texts(store, "a") == set()
    assert texts(store, "b") == {"text 3"}
