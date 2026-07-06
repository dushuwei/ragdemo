from pathlib import Path
import re

from fastapi.testclient import TestClient

from app.main import create_app
from tests.test_auth import FakeRagService, configure_test_env


def test_chat_page_uses_fixed_shell_layout(monkeypatch):
    configure_test_env(monkeypatch)
    client = TestClient(create_app(rag_service=FakeRagService()))

    response = client.get("/chat")

    assert response.status_code == 200
    assert '<body class="chat-page">' in response.text


def test_chat_css_keeps_sidebar_fixed_while_content_scrolls():
    css = (Path(__file__).resolve().parents[1] / "app" / "static" / "app.css").read_text(encoding="utf-8")
    sidebar_rule = re.search(r"\.session-sidebar\s*\{(?P<body>[^}]+)\}", css, re.DOTALL)
    chat_main_rule = re.search(r"\.chat-main\s*\{(?P<body>[^}]+)\}", css, re.DOTALL)
    messages_rule = re.search(r"\.messages\s*\{(?P<body>[^}]+)\}", css, re.DOTALL)

    assert sidebar_rule is not None
    assert "position: fixed;" in sidebar_rule.group("body")
    assert "height: 100dvh;" in sidebar_rule.group("body")
    assert "width: var(--session-sidebar-width);" in sidebar_rule.group("body")

    assert chat_main_rule is not None
    assert "grid-column: 2;" in chat_main_rule.group("body")
    assert "overflow: hidden;" in chat_main_rule.group("body")

    assert messages_rule is not None
    assert "overflow-y: auto;" in messages_rule.group("body")
