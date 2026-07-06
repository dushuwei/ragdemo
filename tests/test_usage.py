from datetime import datetime, timezone

from app.usage import DbUsageStore, UsageRecord


class FakeSession:
    def __init__(self):
        self.events = []
        self.items = []

    def __enter__(self):
        return self

    def __exit__(self, *exc_info):
        return False

    def add(self, item):
        self.events.append(("add", type(item).__name__))
        self.items.append(item)

    def commit(self):
        self.events.append(("commit",))

    def execute(self, *args, **kwargs):
        self.events.append(("execute",))
        return self

    def scalars(self, *args, **kwargs):
        self.events.append(("scalars",))
        return self

    def all(self):
        return self.items


def test_usage_store_records_a_model_call_and_summarizes_it():
    fake_session = FakeSession()
    store = DbUsageStore(session_factory=lambda: fake_session)

    store.record(
        UsageRecord(
            provider="openai_compatible",
            model="gpt-5.5",
            status="success",
            prompt_tokens=12,
            completion_tokens=8,
            total_tokens=20,
            latency_ms=430,
            error_message=None,
            created_at=datetime(2026, 6, 24, tzinfo=timezone.utc),
        )
    )

    summary = store.summary(days=7)

    assert fake_session.events[:2] == [("add", "ModelUsage"), ("commit",)]
    assert summary["totals"]["requests"] == 1
    assert summary["totals"]["total_tokens"] == 20
    assert summary["by_model"][0]["model"] == "gpt-5.5"
