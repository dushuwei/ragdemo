# Usage Dashboard Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add a site-wide usage dashboard that records each model call and shows aggregate token, request, latency, and failure statistics.

**Architecture:** Introduce a dedicated usage table and store so each chat model attempt can be recorded without bloating chat history. Expose an authenticated `/usage` page backed by `/api/usage/summary`; keep aggregation server-side for totals, daily trend, per-model breakdown, and recent failures. The chat path only needs one additional dependency: a usage recorder passed into the generator.

**Tech Stack:** FastAPI, SQLAlchemy, Alembic, Jinja2, plain JavaScript, existing OpenAI SDK.

---

### Task 1: Add usage storage and aggregation

**Files:**
- Create: `app/usage.py`
- Modify: `app/models.py`
- Create: `migrations/versions/0002_model_usage.py`
- Test: `tests/test_usage.py`

- [ ] **Step 1: Write the failing test**

```python
from datetime import datetime, timezone

from app.usage import DbUsageStore, UsageRecord


class FakeSession:
    def __init__(self):
        self.events = []
        self.records = []

    def __enter__(self):
        return self

    def __exit__(self, *exc_info):
        return False

    def add(self, item):
        self.events.append(("add", type(item).__name__))
        self.records.append(item)

    def commit(self):
        self.events.append(("commit",))

    def execute(self, *args, **kwargs):
        return self

    def scalars(self, *args, **kwargs):
        return self

    def all(self):
        return []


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

    assert summary["totals"]["requests"] == 1
    assert summary["totals"]["total_tokens"] == 20
    assert summary["by_model"][0]["model"] == "gpt-5.5"
```

- [ ] **Step 2: Run test to verify it fails**

Run: `.venv/bin/python -m pytest tests/test_usage.py -q`
Expected: fail because `app.usage` and `model_usage` storage do not exist yet.

- [ ] **Step 3: Write minimal implementation**

Add a new `ModelUsage` table in `app/models.py` with:

```python
class ModelUsage(Base):
    __tablename__ = "model_usage"

    id: Mapped[int] = mapped_column(primary_key=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    provider: Mapped[str] = mapped_column(String(40), nullable=False)
    model: Mapped[str] = mapped_column(String(80), nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False)
    prompt_tokens: Mapped[int | None] = mapped_column(Integer)
    completion_tokens: Mapped[int | None] = mapped_column(Integer)
    total_tokens: Mapped[int | None] = mapped_column(Integer)
    latency_ms: Mapped[int | None] = mapped_column(Integer)
    error_message: Mapped[str | None] = mapped_column(Text)
```

Create `app/usage.py` with:

```python
@dataclass
class UsageRecord:
    provider: str
    model: str
    status: str
    prompt_tokens: int | None
    completion_tokens: int | None
    total_tokens: int | None
    latency_ms: int | None
    error_message: str | None
    created_at: datetime | None = None


class DbUsageStore:
    def record(self, record: UsageRecord) -> None: ...
    def summary(self, days: int = 7) -> dict: ...
```

Make `summary()` return totals, a `by_model` list, a `daily` list, and `recent_failures`.

Add migration `0002_model_usage.py` that creates the table and indexes on `created_at`, `model`, and `status`.

- [ ] **Step 4: Run test to verify it passes**

Run: `.venv/bin/python -m pytest tests/test_usage.py -q`
Expected: pass.

- [ ] **Step 5: Commit**

```bash
git add app/usage.py app/models.py migrations/versions/0002_model_usage.py tests/test_usage.py
git commit -m "feat: add model usage storage"
```

### Task 2: Record usage for each model attempt

**Files:**
- Modify: `app/rag/generator.py`
- Modify: `app/main.py`
- Test: `tests/test_generator.py`, `tests/test_chat_api.py`

- [ ] **Step 1: Write the failing test**

```python
from types import SimpleNamespace

from app.rag.generator import OpenAIChatGenerator


class Recorder:
    def __init__(self):
        self.records = []

    def record(self, record):
        self.records.append(record)


def test_generator_records_token_usage_on_success(monkeypatch):
    generator = OpenAIChatGenerator(
        api_key="test-key",
        base_url="https://example.com/v1",
        model="gpt-5.5",
        usage_recorder=Recorder().record,
    )
```

Expect the test to assert `status == "success"`, `prompt_tokens == 12`, `completion_tokens == 8`, and `total_tokens == 20` when the mocked OpenAI response exposes `usage`.

Also add a failure-path test that raises from the OpenAI client and asserts:

```python
assert answer.answer.startswith("1人（游凯超）获得苹果学者奖学金")
assert recorder.records[0].status == "fallback"
assert recorder.records[0].total_tokens is None
```

- [ ] **Step 2: Run test to verify it fails**

Run: `.venv/bin/python -m pytest tests/test_generator.py tests/test_chat_api.py -q`
Expected: fail because `usage_recorder` is not wired and no usage event is emitted yet.

- [ ] **Step 3: Write minimal implementation**

Extend `OpenAIChatGenerator` to accept `usage_recorder: Callable[[UsageRecord], None] | None = None`, capture `response.usage`, measure latency with `time.perf_counter()`, and emit one `UsageRecord` for both success and fallback paths. In `app/main.py`, create a `usage_store` alongside `history_store` and pass `usage_store.record` into the generator.

- [ ] **Step 4: Run test to verify it passes**

Run: `.venv/bin/python -m pytest tests/test_generator.py tests/test_chat_api.py -q`
Expected: pass.

- [ ] **Step 5: Commit**

```bash
git add app/rag/generator.py app/main.py tests/test_generator.py tests/test_chat_api.py
git commit -m "feat: record model usage from chat calls"
```

### Task 3: Add the usage dashboard page and API

**Files:**
- Modify: `app/main.py`
- Create: `app/templates/usage.html`
- Create: `app/static/usage.js`
- Modify: `app/static/app.css`
- Modify: `app/templates/chat.html`
- Test: `tests/test_usage_page.py`, `tests/test_chat_js.py`

- [ ] **Step 1: Write the failing test**

```python
from fastapi.testclient import TestClient

from app.main import create_app


class FakeUsageStore:
    def summary(self, days: int = 7):
        return {
            "totals": {"requests": 3, "success_requests": 2, "failed_requests": 1, "total_tokens": 120},
            "by_model": [{"model": "gpt-5.5", "requests": 3, "total_tokens": 120}],
            "daily": [{"date": "2026-06-24", "requests": 3, "total_tokens": 120}],
            "recent_failures": [],
        }


def test_usage_summary_endpoint_returns_aggregates(monkeypatch):
    client = TestClient(create_app(usage_store=FakeUsageStore()))
    response = client.get("/api/usage/summary")
    assert response.status_code == 200
    assert response.json()["totals"]["requests"] == 3
```

Also add a browser test for `usage.js` that stubs `fetch("/api/usage/summary")` and asserts the page renders the total request count and model row text.

- [ ] **Step 2: Run test to verify it fails**

Run: `.venv/bin/python -m pytest tests/test_usage_page.py tests/test_chat_js.py -q`
Expected: fail because `/usage` and `/api/usage/summary` do not exist and no dashboard renderer is present.

- [ ] **Step 3: Write minimal implementation**

Add:

```python
@app.get("/usage", response_class=HTMLResponse)
def usage_page(request: Request, user: str = Depends(current_user)):
    del user
    return templates.TemplateResponse("usage.html", {"request": request})


@app.get("/api/usage/summary")
def usage_summary(user: str = Depends(current_user)):
    del user
    return usage_store.summary(days=7)
```

Create `usage.html` with a `#usage-summary` container, totals cards, a per-model table, and a `#usage-refresh` button. Create `usage.js` to fetch the summary and render the totals, daily rows, and recent failures. Add a `Usage` link/button to `chat.html`. Style the page in `app/static/app.css` using the same restrained layout as chat.

- [ ] **Step 4: Run test to verify it passes**

Run: `.venv/bin/python -m pytest tests/test_usage_page.py tests/test_chat_js.py -q`
Expected: pass.

- [ ] **Step 5: Commit**

```bash
git add app/main.py app/templates/usage.html app/templates/chat.html app/static/usage.js app/static/app.css tests/test_usage_page.py tests/test_chat_js.py
git commit -m "feat: add usage dashboard"
```

### Task 4: Verify end-to-end usage reporting

**Files:**
- Modify: `README.md` if the dashboard path should be documented

- [ ] **Step 1: Run the full test suite**

Run: `.venv/bin/python -m pytest -q`
Expected: all tests pass with the new usage coverage.

- [ ] **Step 2: Restart the service and inspect the dashboard**

Run: `sudo -n systemctl restart ragdemo.service`
Then open `/usage` and verify the totals and recent failures update after sending chat requests.

- [ ] **Step 3: Commit any documentation update**

```bash
git add README.md
git commit -m "docs: document usage dashboard"
```

