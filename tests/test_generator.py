from types import SimpleNamespace

from app.rag.generator import OpenAIChatGenerator
from app.usage import UsageRecord


class Context:
    title = "软件学院博士生游凯超入选2023年“苹果学者计划”"
    url = "https://www.thss.tsinghua.edu.cn/info/1024/2089.htm"
    text = "1人（游凯超）获得苹果学者奖学金。"


class Recorder:
    def __init__(self):
        self.records = []

    def record(self, record):
        self.records.append(record)


def test_openai_chat_generator_records_token_usage_on_success(monkeypatch):
    recorder = Recorder()
    generator = OpenAIChatGenerator(
        api_key="test-key",
        base_url="https://example.com/v1",
        model="gpt-5",
        usage_recorder=recorder.record,
    )

    response = SimpleNamespace(
        choices=[SimpleNamespace(message=SimpleNamespace(content='{"answer":"A","citations":[{"title":"t","url":"u"}]}'))],
        usage=SimpleNamespace(prompt_tokens=12, completion_tokens=8, total_tokens=20),
    )

    monkeypatch.setattr(generator.client.chat.completions, "create", lambda **kwargs: response)

    answer = generator.generate("获得苹果学者奖学金的是谁", [Context()])

    assert answer.answer == "A"
    assert len(recorder.records) == 1
    assert isinstance(recorder.records[0], UsageRecord)
    assert recorder.records[0].status == "success"
    assert recorder.records[0].prompt_tokens == 12
    assert recorder.records[0].completion_tokens == 8
    assert recorder.records[0].total_tokens == 20


def test_openai_chat_generator_falls_back_when_upstream_fails(monkeypatch):
    recorder = Recorder()
    generator = OpenAIChatGenerator(
        api_key="test-key",
        base_url="https://example.com/v1",
        model="gpt-5",
        usage_recorder=recorder.record,
    )

    def raise_upstream_error(**kwargs):
        del kwargs
        raise RuntimeError("upstream service temporarily unavailable")

    monkeypatch.setattr(generator.client.chat.completions, "create", raise_upstream_error)

    answer = generator.generate("获得苹果学者奖学金的是谁", [Context()])

    assert "1人（游凯超）获得苹果学者奖学金" in answer.answer
    assert answer.citations == [{"title": Context.title, "url": Context.url}]
    assert len(recorder.records) == 1
    assert recorder.records[0].status == "fallback"
    assert recorder.records[0].total_tokens is None
