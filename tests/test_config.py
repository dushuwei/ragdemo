from app.config import Settings


def test_inside_tke_model_env_takes_precedence(monkeypatch):
    monkeypatch.setenv("GPT55_PROXY_BASE_URL", "https://api.wellau.com/v1")
    monkeypatch.setenv("GPT55_PROXY_API_KEY", "test-final-key")
    monkeypatch.setenv("GPT55_FINAL_ANSWER_MODEL", "gpt-5.5")
    monkeypatch.setenv("GPT55_REASONING_EFFORT", "low")
    monkeypatch.setenv("OPENAI_EMBEDDING_BASE_URL", "https://api.openai.com/v1")
    monkeypatch.setenv("OPENAI_EMBEDDING_API_KEY", "test-embedding-key")
    monkeypatch.setenv("OPENAI_EMBEDDING_MODEL", "text-embedding-3-large")
    monkeypatch.setenv("LLM_BASE_URL", "https://legacy.example/v1")
    monkeypatch.setenv("LLM_API_KEY", "legacy-key")
    monkeypatch.setenv("LLM_MODEL", "gpt-4o-mini")
    monkeypatch.setenv("EMBEDDING_MODEL", "legacy-embedding")

    settings = Settings(_env_file=None)

    assert settings.llm_base_url == "https://api.wellau.com/v1"
    assert settings.llm_api_key == "test-final-key"
    assert settings.llm_model == "gpt-5.5"
    assert settings.llm_reasoning_effort == "low"
    assert settings.embedding_base_url == "https://api.openai.com/v1"
    assert settings.embedding_api_key == "test-embedding-key"
    assert settings.embedding_model == "text-embedding-3-large"


def test_legacy_model_env_is_still_supported(monkeypatch):
    monkeypatch.delenv("GPT55_PROXY_BASE_URL", raising=False)
    monkeypatch.delenv("GPT55_PROXY_API_KEY", raising=False)
    monkeypatch.delenv("GPT55_FINAL_ANSWER_MODEL", raising=False)
    monkeypatch.delenv("GPT55_REASONING_EFFORT", raising=False)
    monkeypatch.delenv("OPENAI_EMBEDDING_BASE_URL", raising=False)
    monkeypatch.delenv("OPENAI_EMBEDDING_API_KEY", raising=False)
    monkeypatch.delenv("OPENAI_EMBEDDING_MODEL", raising=False)
    monkeypatch.setenv("LLM_BASE_URL", "https://legacy.example/v1")
    monkeypatch.setenv("LLM_API_KEY", "legacy-key")
    monkeypatch.setenv("LLM_MODEL", "legacy-model")
    monkeypatch.setenv("EMBEDDING_MODEL", "legacy-embedding")

    settings = Settings(_env_file=None)

    assert settings.llm_base_url == "https://legacy.example/v1"
    assert settings.llm_api_key == "legacy-key"
    assert settings.llm_model == "legacy-model"
    assert settings.embedding_base_url == "https://legacy.example/v1"
    assert settings.embedding_api_key == "legacy-key"
    assert settings.embedding_model == "legacy-embedding"
