from functools import lru_cache

from pydantic import AliasChoices, Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_env: str = "local"
    app_base_url: str = "http://localhost:8000"
    session_secret: str = Field(default="dev-session-secret-change-me", min_length=16)
    auth_enabled: bool = False
    auth_username: str = "demo"
    auth_password: str = Field(default="password123", min_length=8)
    database_url: str = "postgresql+psycopg://ragdemo_user:change-me@127.0.0.1:55432/ragdemo_db"

    target_site: str = "https://www.thss.tsinghua.edu.cn"
    crawl_user_agent: str = "ragdemo-interview-bot/1.0 contact@example.com"
    crawl_rate_limit_seconds: float = 0.75
    crawl_max_pages: int = 1200

    embedding_provider: str = "hash"
    embedding_model: str = Field(
        default="BAAI/bge-m3",
        validation_alias=AliasChoices("OPENAI_EMBEDDING_MODEL", "EMBEDDING_MODEL"),
    )
    embedding_dim: int = 1024
    embedding_base_url: str = Field(
        default="https://api.openai.com/v1",
        validation_alias=AliasChoices("OPENAI_EMBEDDING_BASE_URL", "LLM_BASE_URL"),
    )
    embedding_api_key: str = Field(
        default="",
        validation_alias=AliasChoices("OPENAI_EMBEDDING_API_KEY", "LLM_API_KEY"),
    )

    llm_provider: str = "openai_compatible"
    llm_base_url: str = Field(
        default="https://api.wellau.com/v1",
        validation_alias=AliasChoices("GPT55_PROXY_BASE_URL", "LLM_BASE_URL"),
    )
    llm_api_key: str = Field(
        default="",
        validation_alias=AliasChoices("GPT55_PROXY_API_KEY", "LLM_API_KEY"),
    )
    llm_model: str = Field(
        default="gpt-5.5",
        validation_alias=AliasChoices("GPT55_FINAL_ANSWER_MODEL", "LLM_MODEL"),
    )
    llm_reasoning_effort: str = Field(
        default="",
        validation_alias=AliasChoices("GPT55_REASONING_EFFORT", "LLM_REASONING_EFFORT"),
    )


@lru_cache
def get_settings() -> Settings:
    return Settings()
