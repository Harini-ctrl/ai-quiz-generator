
import re

from langchain_core.documents import Document
from langchain_core.embeddings import Embeddings
from langchain_google_genai import GoogleGenerativeAIEmbeddings
from langchain_qdrant import QdrantVectorStore
from qdrant_client import QdrantClient, models

from quizgecko.core.config import settings
from quizgecko.core.llm import require_api_key, require_model


def get_embeddings() -> GoogleGenerativeAIEmbeddings:
    model = require_model(
        settings.gemini_embedding_model, "GEMINI_EMBEDDING_MODEL"
    )
    return GoogleGenerativeAIEmbeddings(model=model, google_api_key=require_api_key())


def get_qdrant_client() -> QdrantClient:
    return QdrantClient(
        url=settings.qdrant_url, api_key=settings.qdrant_api_key or None
    )


def get_vector_store(
    client: QdrantClient | None = None, embeddings: Embeddings | None = None
) -> QdrantVectorStore:
    """Connect to Qdrant and create the collection the first time."""
    client = client or get_qdrant_client()
    embeddings = embeddings or get_embeddings()
    name = _collection_name(embeddings)

    try:
        exists = client.collection_exists(name)
    except Exception as error:
        raise RuntimeError(
            f"Cannot reach Qdrant at {settings.qdrant_url}. "
            "Start it with: docker compose up -d"
        ) from error

    if not exists:
        # Ask the model for one vector to learn how long its vectors are.
        size = len(embeddings.embed_query("vector size check"))
        client.create_collection(
            name,
            vectors_config=models.VectorParams(size=size, distance=models.Distance.COSINE),
        )
    _create_indexes(client, name)

    return QdrantVectorStore(client=client, collection_name=name, embedding=embeddings)



def _create_indexes(client: QdrantClient, name: str) -> None:
    """Index the fields we filter by. Qdrant Cloud refuses to filter without this."""
    indexed = client.get_collection(name).payload_schema or {}
    for field in ("metadata.workspace_id", "metadata.source_id"):
        if field not in indexed:
            client.create_payload_index(
                name, field, field_schema=models.PayloadSchemaType.KEYWORD, wait=True
            )


def _collection_name(embeddings: Embeddings) -> str:
    model = getattr(embeddings, "model", "test")
    return "quizgecko_" + re.sub(r"[^a-zA-Z0-9]+", "_", model)


def workspace_filter(workspace_id: str, source_id: str | None = None) -> models.Filter:
    """Match only one workspace's chunks, optionally only one source in it."""
    conditions = [_equals("metadata.workspace_id", workspace_id)]
    if source_id:
        conditions.append(_equals("metadata.source_id", source_id))
    return models.Filter(must=conditions)

def _equals(key: str, value: str) -> models.FieldCondition:
    return models.FieldCondition(key=key, match=models.MatchValue(value=value))

def delete_vectors(
    client: QdrantClient, workspace_id: str, source_id: str | None = None
) -> None:
    """Delete one source's chunks, or the whole workspace's, from our collections."""
    selector = models.FilterSelector(filter=workspace_filter(workspace_id, source_id))
    for collection in client.get_collections().collections:
        # There is one collection per embedding model that has been used.
        if collection.name.startswith("quizgecko_"):
            client.delete(collection.name, points_selector=selector)


def replace_source(
    store: QdrantVectorStore, chunks: list[Document], workspace_id: str, source_id: str
) -> None:
    """Save a source's chunks and remove any left over from an earlier version."""
    ids = [chunk.id for chunk in chunks]
    # Add first: if embedding fails, the old version is still there.
    store.add_documents(chunks, ids=ids)

    stale = workspace_filter(workspace_id, source_id)
    stale.must_not = [models.HasIdCondition(has_id=ids)]

    store.client.delete(
        store.collection_name, points_selector=models.FilterSelector(filter=stale)
    )
