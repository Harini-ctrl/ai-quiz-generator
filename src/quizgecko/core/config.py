from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    gemini_api_key: str
    gemini_text_model: str | None = None
    gemini_vision_model: str | None = None  # documents and images
    gemini_audio_model: str | None = None
    gemini_embedding_model: str | None = None
    qdrant_url: str = "http://localhost:6333"
    qdrant_api_key: str | None = None

    database_url: str = "postgresql://quizgecko:quizgecko@localhost:5432/quizgecko"
    s3_endpoint_url: str = "http://localhost:9000"
    s3_access_key: str = "quizgecko"
    s3_secret_key: str = "quizgecko-secret"
    s3_bucket: str = "quizgecko"
    s3_region: str = ""  # empty for MinIO
    s3_addressing_style: str = ""
    max_upload_mb: int = 25
    max_sources_per_workspace: int = 20
    max_question_chars: int = 2000
    tavily_api_key: str | None = None
    max_web_chars: int = 200_000

    frontend_dir: str = "frontend/dist"

    redis_url: str = "redis://localhost:6379/0"
    chat_memory_turns: int = 5
    chat_memory_minutes: int = 30

    langfuse_public_key: str | None = None
    langfuse_secret_key: str | None = None
    langfuse_base_url: str = "https://cloud.langfuse.com"

    model_config = SettingsConfigDict(
        env_file=".env",  # relative to the folder you run commands from
        env_file_encoding="utf-8",
        extra="ignore",
    )


settings = Settings()