from fastapi.testclient import TestClient

from app.main import create_app
from app.rag.service import RagAnswer


class FakeRagService:
    def answer(self, message: str, session_id: str | None = None) -> RagAnswer:
        return RagAnswer(
            answer=f"回答: {message}",
            citations=[{"title": "来源文章", "url": "https://example.com/a"}],
            session_id=session_id or "test-session",
        )


def configure_test_env(monkeypatch):
    monkeypatch.setenv("APP_BASE_URL", "http://testserver")
    monkeypatch.setenv("SESSION_SECRET", "x" * 32)
    monkeypatch.delenv("AUTH_ENABLED", raising=False)
    monkeypatch.setenv("AUTH_USERNAME", "demo")
    monkeypatch.setenv("AUTH_PASSWORD", "password123")
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://u:p@localhost:55432/db")


def test_chat_requires_login(monkeypatch):
    configure_test_env(monkeypatch)
    monkeypatch.setenv("AUTH_ENABLED", "true")
    client = TestClient(create_app(rag_service=FakeRagService()))

    response = client.get("/chat", follow_redirects=False)

    assert response.status_code == 303
    assert response.headers["location"] == "/login"


def test_login_allows_chat_api(monkeypatch):
    configure_test_env(monkeypatch)
    monkeypatch.setenv("AUTH_ENABLED", "true")
    client = TestClient(create_app(rag_service=FakeRagService()))

    login = client.post("/login", data={"username": "demo", "password": "password123"}, follow_redirects=False)
    response = client.post("/api/chat", json={"message": "软件学院技术交流会在哪天？"})

    assert login.status_code == 303
    assert response.status_code == 200
    assert response.json()["answer"] == "回答: 软件学院技术交流会在哪天？"
    assert response.json()["citations"][0]["title"] == "来源文章"


def test_auth_disabled_allows_chat_without_login(monkeypatch):
    configure_test_env(monkeypatch)
    client = TestClient(create_app(rag_service=FakeRagService()))

    page = client.get("/chat", follow_redirects=False)
    response = client.post("/api/chat", json={"message": "软件学院技术交流会在哪天？"})

    assert page.status_code == 200
    assert response.status_code == 200
    assert response.json()["answer"] == "回答: 软件学院技术交流会在哪天？"
