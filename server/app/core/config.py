from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

_ROOT_ENV_FILE = Path(__file__).resolve().parents[3] / ".env"
_SERVER_ENV_FILE = Path(__file__).resolve().parents[2] / ".env"


class Settings(BaseSettings):
    app_name: str = "Ecommerce Agent Server"
    api_prefix: str = "/api"
    database_url: str = (
        "postgresql+psycopg://postgres:postgres@localhost:54329/ecommerce_agent"
    )
    cors_origins: list[str] = [
        "http://localhost:3001",
        "http://127.0.0.1:3001",
    ]
    embedding_dimension: int = 512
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
    # Harness-first observability: when set, every LLM call captured during a
    # runtime turn is persisted to this directory as a replayable cassette.
    llm_cassette_dir: str | None = None
    # Phase 1: LLM-driven understand layer. Off by default — the rule chain
    # remains the sole source of truth until the harness proves the LLM path.
    agent_understand_llm_enabled: bool = False
    # Confidence floor for the understand layer to drive the turn. Below this
    # the rule chain stays the source of truth (fall back, do not hand off).
    agent_understand_min_confidence: float = 0.6
    # Phase 4: LLM-driven tool planner. Off ⇒ the rule-based scenario→tool
    # mapping remains the sole planner.
    agent_tool_planner_llm_enabled: bool = False
    # Phase 2: unified LLM expression layer. Off ⇒ templates own the reply.
    agent_synthesize_llm_enabled: bool = False
    agent_persona: str = (
        "平台电商智能客服：语气亲切、专业、简洁，像一个耐心真人客服；"
        "用中文口语，适度称'您'，不啰嗦、不说教、不机器味。"
    )
    # Phase 4 persona dynamic: used when the user is frustrated/angry/urgent.
    agent_persona_empathetic: str = (
        "平台电商智能客服，此刻用户情绪明显不好（烦躁/生气/着急）："
        "先简短共情（'抱歉让您着急了'之类，不油腻不长），再给明确结论或下一步；"
        "语气更温和、不辩解、不推诿，能办的马上办，不能办的给清楚的人工转接路径。"
    )
    # Phase 3: harness LLM-judge cassette path + mode (replay|record).
    # When set, run_judge_baseline replays recorded scores for CI determinism.
    harness_judge_llm_cassette: str | None = None
    harness_judge_llm_mode: str = "replay"
    llm_api_key: str | None = None
    llm_base_url: str | None = None
    llm_organization: str | None = None
    llm_project: str | None = None
    openai_api_key: str | None = None
    openai_base_url: str | None = None
    openai_organization: str | None = None
    openai_project: str | None = None

    model_config = SettingsConfigDict(
        env_file=(
            str(_ROOT_ENV_FILE),
            str(_SERVER_ENV_FILE),
            ".env",
        ),
        env_file_encoding="utf-8",
        extra="ignore",
    )


settings = Settings()
