from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    openai_api_key: str = ""
    llm_model: str = "gpt-5"

    database_url: str = "postgresql://trustlens:trustlens@localhost:5432/trustlens"

    embedding_model: str = "text-embedding-3-small"
    embedding_dim: int = 1536

    retrieval_min_similarity: float = 0.55
    retrieval_top_k: int = 5

    max_text_length: int = 20_000
    max_claims_per_request: int = 40

    internal_service_token: str = "change-me-dev-token"


settings = Settings()
