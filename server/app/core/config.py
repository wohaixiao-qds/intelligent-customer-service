from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "Ecommerce Agent Server"
    api_prefix: str = "/api"
    database_url: str = (
        "postgresql+psycopg://postgres:postgres@localhost:54329/ecommerce_agent"
    )
    cors_origins: list[str] = [
        "http://localhost:3000",
        "http://localhost:3001",
        "http://127.0.0.1:3000",
        "http://127.0.0.1:3001",
    ]
    embedding_dimension: int = 1536
    auth_secret_key: str = "dev-enterprise-auth-secret"
    auth_token_expire_minutes: int = 720
    password_hash_iterations: int = 120000
    llm_default_backend: str = "mock"
    llm_fallback_backend: str | None = "mock"
    llm_backend_profiles_json: str | None = None
    llm_default_model: str = "gpt-4.1-mini"
    llm_timeout_seconds: float = 15.0
    llm_router_enabled: bool = False
    llm_response_enabled: bool = False
    llm_api_key: str | None = None
    llm_base_url: str | None = None
    llm_organization: str | None = None
    llm_project: str | None = None
    openai_api_key: str | None = None
    openai_base_url: str | None = None
    openai_organization: str | None = None
    openai_project: str | None = None

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


settings = Settings()
