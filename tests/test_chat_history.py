from fastapi.testclient import TestClient

from app.chat_history import DbHistoryStore
from app.main import create_app
from app.models import ChatMessage, ChatSession
from app.rag.service import RagAnswer
from tests.test_auth import configure_test_env


class FakeRagService:
    def answer(self, message: str, session_id: str | None = None) -> RagAnswer:
        return RagAnswer(
            answer=f"回答: {message}",
            citations=[{"title": "来源文章", "url": "https://example.com/a"}],
            session_id=session_id or "generated-session",
        )


class FakeHistoryStore:
    def __init__(self, messages=None, sessions=None):
        self.messages = messages or []
        self.sessions = sessions or []
        self.saved_turns = []

    def save_turn(self, *, session_id: str, question: str, answer: str, citations: list[dict[str, str]]) -> None:
        self.saved_turns.append(
            {
                "session_id": session_id,
                "question": question,
                "answer": answer,
                "citations": citations,
            }
        )

    def get_messages(self, session_id: str):
        self.requested_session_id = session_id
        return self.messages

    def list_sessions(self):
        return self.sessions


def login(client: TestClient):
    return client.post("/login", data={"username": "demo", "password": "password123"}, follow_redirects=False)


def test_chat_api_saves_each_turn_to_session_history(monkeypatch):
    configure_test_env(monkeypatch)
    history_store = FakeHistoryStore()
    client = TestClient(create_app(rag_service=FakeRagService(), history_store=history_store))
    login(client)

    response = client.post("/api/chat", json={"message": "软件学院技术交流会在哪天？"})

    assert response.status_code == 200
    assert history_store.saved_turns == [
        {
            "session_id": "generated-session",
            "question": "软件学院技术交流会在哪天？",
            "answer": "回答: 软件学院技术交流会在哪天？",
            "citations": [{"title": "来源文章", "url": "https://example.com/a"}],
        }
    ]


def test_chat_history_endpoint_returns_saved_session_messages(monkeypatch):
    configure_test_env(monkeypatch)
    history_store = FakeHistoryStore(
        messages=[
            {"role": "user", "content": "问题", "citations": []},
            {"role": "assistant", "content": "回答", "citations": [{"title": "来源", "url": "https://example.com"}]},
        ]
    )
    client = TestClient(create_app(rag_service=FakeRagService(), history_store=history_store))
    login(client)

    response = client.get("/api/chat/history", params={"session_id": "session-1"})

    assert response.status_code == 200
    assert history_store.requested_session_id == "session-1"
    assert response.json()["messages"] == history_store.messages


def test_chat_sessions_endpoint_returns_history_list(monkeypatch):
    configure_test_env(monkeypatch)
    history_store = FakeHistoryStore(
        sessions=[
            {"id": "session-1", "title": "第一轮问题", "message_count": 2},
            {"id": "session-2", "title": "第二轮问题", "message_count": 4},
        ]
    )
    client = TestClient(create_app(rag_service=FakeRagService(), history_store=history_store))
    login(client)

    response = client.get("/api/chat/sessions")

    assert response.status_code == 200
    assert response.json()["sessions"] == history_store.sessions


class FakeDbSession:
    def __init__(self):
        self.events = []

    def __enter__(self):
        return self

    def __exit__(self, *exc_info):
        return False

    def get(self, model, key):
        self.events.append(("get", model, key))
        return None

    def add(self, item):
        self.events.append(("add", type(item)))

    def flush(self):
        self.events.append(("flush",))

    def commit(self):
        self.events.append(("commit",))


def test_db_history_store_flushes_new_session_before_messages():
    fake_session = FakeDbSession()
    store = DbHistoryStore(session_factory=lambda: fake_session)

    store.save_turn(session_id="session-1", question="问题", answer="回答", citations=[])

    assert fake_session.events[:5] == [
        ("get", ChatSession, "session-1"),
        ("add", ChatSession),
        ("flush",),
        ("add", ChatMessage),
        ("add", ChatMessage),
    ]
