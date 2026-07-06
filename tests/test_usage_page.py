import subprocess
import textwrap
from pathlib import Path

from fastapi.testclient import TestClient

from app.main import create_app
from tests.test_auth import configure_test_env


class FakeUsageStore:
    def summary(self, days: int = 7):
        return {
            "totals": {
                "requests": 3,
                "success_requests": 2,
                "failed_requests": 1,
                "prompt_tokens": 70,
                "completion_tokens": 50,
                "total_tokens": 120,
                "avg_latency_ms": 250,
            },
            "by_model": [{"provider": "openai_compatible", "model": "gpt-5.5", "requests": 3, "total_tokens": 120}],
            "daily": [{"date": "2026-06-24", "requests": 3, "total_tokens": 120}],
            "recent_failures": [],
        }


def test_usage_summary_endpoint_returns_aggregates(monkeypatch):
    configure_test_env(monkeypatch)
    client = TestClient(create_app(usage_store=FakeUsageStore()))

    response = client.get("/api/usage/summary")

    assert response.status_code == 200
    assert response.json()["totals"]["requests"] == 3


def test_usage_page_renders_shell(monkeypatch):
    configure_test_env(monkeypatch)
    client = TestClient(create_app(usage_store=FakeUsageStore()))

    response = client.get("/usage")

    assert response.status_code == 200
    assert "模型使用情况" in response.text
    assert "/static/usage.js" in response.text


def test_usage_js_renders_summary():
    usage_js = Path(__file__).resolve().parents[1] / "app" / "static" / "usage.js"
    script = textwrap.dedent(
        f"""
        const fs = require("fs");
        const vm = require("vm");

        class Element {{
          constructor(tag) {{
            this.tag = tag;
            this.children = [];
            this.listeners = {{}};
            this.className = "";
            this._textContent = "";
          }}

          set textContent(value) {{
            this._textContent = String(value);
            this.children = [];
          }}

          get textContent() {{
            return this._textContent + this.children.map((child) => child.textContent).join("");
          }}

          appendChild(child) {{
            this.children.push(child);
            return child;
          }}

          addEventListener(event, handler) {{
            this.listeners[event] = handler;
          }}
        }}

        const elements = {{
          "#usage-totals": new Element("section"),
          "#usage-models": new Element("tbody"),
          "#usage-daily": new Element("tbody"),
          "#usage-failures": new Element("section"),
          "#usage-refresh": new Element("button"),
        }};

        const sandbox = {{
          document: {{
            querySelector: (selector) => elements[selector],
            createElement: (tag) => new Element(tag),
          }},
          fetch: async (url) => {{
            if (url !== "/api/usage/summary") {{
              throw new Error(`unexpected url ${{url}}`);
            }}
            return {{
              ok: true,
              json: async () => ({{
                totals: {{ requests: 3, success_requests: 2, failed_requests: 1, total_tokens: 120, prompt_tokens: 70, completion_tokens: 50, avg_latency_ms: 250 }},
                by_model: [{{ provider: "openai_compatible", model: "gpt-5.5", requests: 3, total_tokens: 120 }}],
                daily: [{{ date: "2026-06-24", requests: 3, total_tokens: 120 }}],
                recent_failures: [],
              }}),
            }};
          }},
          setTimeout,
          JSON,
          Error,
        }};

        vm.runInNewContext(fs.readFileSync("{usage_js}", "utf8"), sandbox);

        async function run() {{
          await Promise.resolve();
          await Promise.resolve();
          await new Promise((resolve) => setTimeout(resolve, 0));
          const text = Object.values(elements).map((element) => element.textContent).join("\\n");
          if (!text.includes("3") || !text.includes("gpt-5.5") || !text.includes("120")) {{
            throw new Error(`usage summary was not rendered: ${{text}}`);
          }}
        }}

        run().catch((error) => {{
          console.error(error.message);
          process.exit(1);
        }});
        """
    )

    result = subprocess.run(["node", "-e", script], text=True, capture_output=True, check=False)

    assert result.returncode == 0, result.stderr
