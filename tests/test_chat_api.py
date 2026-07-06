from fastapi.testclient import TestClient

from app.main import build_rag_service, create_app
from app.rag.service import RagAnswer, RagService
from tests.test_auth import configure_test_env


class FakeRetriever:
    def __init__(self, results):
        self.results = results

    def search(self, query: str, limit: int = 6):
        return self.results


class FakeGenerator:
    def generate(self, question, contexts):
        return RagAnswer(
            answer="根据资料，活动发生在2024年3月18日。",
            citations=[{"title": contexts[0].title, "url": contexts[0].url}],
            session_id="generated",
        )


class Context:
    title = "软件学院举行技术交流会"
    url = "https://www.thss.tsinghua.edu.cn/info/1001/1234.htm"
    text = "发布时间：2024-03-18。软件学院举行技术交流会。"
    score = 0.91


class FailingRagService:
    def answer(self, message: str, session_id: str | None = None):
        del message, session_id
        raise RuntimeError("upstream unavailable")


class RecordingUsageStore:
    def __init__(self):
        self.records = []

    def record(self, record):
        self.records.append(record)


def test_rag_service_returns_generated_answer_with_citations():
    service = RagService(retriever=FakeRetriever([Context()]), generator=FakeGenerator())

    answer = service.answer("活动发生在哪天？")

    assert "2024年3月18日" in answer.answer
    assert answer.citations == [{"title": Context.title, "url": Context.url}]


def test_rag_service_refuses_when_no_context():
    service = RagService(retriever=FakeRetriever([]), generator=FakeGenerator())

    answer = service.answer("不存在的问题")

    assert answer.answer == "当前索引语料中没有找到足够证据回答该问题。"
    assert answer.citations == []


def test_chat_api_returns_json_error_when_service_fails(monkeypatch):
    configure_test_env(monkeypatch)
    client = TestClient(create_app(rag_service=FailingRagService()))

    response = client.post("/api/chat", json={"message": "软件学院技术交流会在哪天？"})

    assert response.status_code == 502
    assert response.json()["error"] == "聊天服务暂时不可用，请稍后再试"


def test_build_rag_service_accepts_usage_recorder(monkeypatch):
    configure_test_env(monkeypatch)

    recorder = RecordingUsageStore().record
    captured = {}

    class FakeOpenAIChatGenerator:
        def __init__(self, **kwargs):
            captured.update(kwargs)

        def generate(self, question, contexts):
            del question, contexts
            return RagAnswer(answer="", citations=[])

    monkeypatch.setenv("GPT55_PROXY_API_KEY", "test-key")
    monkeypatch.setattr("app.main.OpenAIChatGenerator", FakeOpenAIChatGenerator)
    service = build_rag_service(usage_recorder=recorder)

    assert service is not None
    assert captured["usage_recorder"] is recorder


def test_create_app_builds_default_service_with_usage_recorder(monkeypatch):
    configure_test_env(monkeypatch)
    captured = {}

    def fake_build_rag_service(usage_recorder=None):
        captured["usage_recorder"] = usage_recorder
        return RagService(retriever=FakeRetriever([Context()]), generator=FakeGenerator())

    monkeypatch.setattr("app.main.build_rag_service", fake_build_rag_service)

    create_app()

    assert captured["usage_recorder"] is not None
