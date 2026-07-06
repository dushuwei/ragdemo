import subprocess
import textwrap
from pathlib import Path


def test_chat_shows_thinking_message_while_waiting_for_answer():
    chat_js = Path(__file__).resolve().parents[1] / "app" / "static" / "chat.js"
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
            this.value = "";
            this.disabled = false;
            this.href = "";
            this.target = "";
            this.rel = "";
            this.scrollTop = 0;
            this.scrollHeight = 0;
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
            child.parentNode = this;
            this.scrollHeight = this.children.length;
            return child;
          }}

          addEventListener(event, handler) {{
            this.listeners[event] = handler;
          }}

          focus() {{}}
        }}

        const elements = {{
          "#chat-form": new Element("form"),
          "#message-input": new Element("textarea"),
          "#messages": new Element("section"),
          "#send-button": new Element("button"),
        }};
        elements["#message-input"].value = "软件学院有什么新闻？";

        let resolveFetch;
        const sandbox = {{
          document: {{
            querySelector: (selector) => elements[selector],
            createElement: (tag) => new Element(tag),
          }},
          fetch: () => new Promise((resolve) => {{
            resolveFetch = resolve;
          }}),
          setTimeout,
          JSON,
          Error,
        }};

        vm.runInNewContext(fs.readFileSync("{chat_js}", "utf8"), sandbox);

        async function run() {{
          const submitPromise = elements["#chat-form"].listeners.submit({{ preventDefault() {{}} }});
          await Promise.resolve();

          const pendingAssistant = elements["#messages"].children.find((node) =>
            node.className === "message assistant" && node.textContent === "Thinking..."
          );
          if (!pendingAssistant) {{
            throw new Error("missing Thinking... assistant message while fetch is pending");
          }}

          resolveFetch({{
            ok: true,
            json: async () => ({{ answer: "最终回答", citations: [], session_id: "s1" }}),
          }});
          await submitPromise;

          const allText = elements["#messages"].children.map((node) => node.textContent).join("\\n");
          if (allText.includes("Thinking...")) {{
            throw new Error("Thinking... message should be replaced after answer arrives");
          }}
          if (!allText.includes("最终回答")) {{
            throw new Error("final answer was not rendered");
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


def test_chat_keeps_thinking_visible_for_fast_answers():
    chat_js = Path(__file__).resolve().parents[1] / "app" / "static" / "chat.js"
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
            this.value = "";
            this.disabled = false;
            this.scrollTop = 0;
            this.scrollHeight = 0;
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

          focus() {{}}
        }}

        const elements = {{
          "#chat-form": new Element("form"),
          "#message-input": new Element("textarea"),
          "#messages": new Element("section"),
          "#send-button": new Element("button"),
        }};
        elements["#message-input"].value = "软件学院有什么新闻？";
        const timers = [];

        const sandbox = {{
          document: {{
            querySelector: (selector) => elements[selector],
            createElement: (tag) => new Element(tag),
          }},
          fetch: async () => ({{
            ok: true,
            json: async () => ({{ answer: "快速回答", citations: [], session_id: "s1" }}),
          }}),
          setTimeout: (callback, milliseconds) => {{
            timers.push({{ callback, milliseconds }});
          }},
          JSON,
          Error,
        }};

        vm.runInNewContext(fs.readFileSync("{chat_js}", "utf8"), sandbox);

        async function run() {{
          const submitPromise = elements["#chat-form"].listeners.submit({{ preventDefault() {{}} }});
          await Promise.resolve();
          await Promise.resolve();
          await Promise.resolve();

          const pendingText = elements["#messages"].children.map((node) => node.textContent).join("\\n");
          if (!pendingText.includes("Thinking...")) {{
            throw new Error("Thinking... should remain visible after a fast answer");
          }}
          if (pendingText.includes("快速回答")) {{
            throw new Error("fast answer replaced Thinking... before the minimum visible delay");
          }}
          if (timers.length !== 1 || timers[0].milliseconds < 300) {{
            throw new Error("minimum Thinking... delay was not scheduled");
          }}

          timers[0].callback();
          await submitPromise;

          const finalText = elements["#messages"].children.map((node) => node.textContent).join("\\n");
          if (finalText.includes("Thinking...")) {{
            throw new Error("Thinking... should be replaced after the minimum delay");
          }}
          if (!finalText.includes("快速回答")) {{
            throw new Error("fast answer was not rendered after the minimum delay");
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


def test_chat_shows_server_error_text_when_response_is_not_json():
    chat_js = Path(__file__).resolve().parents[1] / "app" / "static" / "chat.js"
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
            this.value = "";
            this.disabled = false;
            this.scrollTop = 0;
            this.scrollHeight = 0;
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

          focus() {{}}
        }}

        const elements = {{
          "#chat-form": new Element("form"),
          "#message-input": new Element("textarea"),
          "#messages": new Element("section"),
          "#send-button": new Element("button"),
        }};
        elements["#message-input"].value = "软件学院有什么新闻？";

        const sandbox = {{
          document: {{
            querySelector: (selector) => elements[selector],
            createElement: (tag) => new Element(tag),
          }},
          fetch: async () => ({{
            ok: false,
            text: async () => "Internal Server Error",
            json: async () => {{
              throw new Error("invalid json");
            }},
          }}),
          setTimeout: (callback) => callback(),
          JSON,
          Error,
        }};

        vm.runInNewContext(fs.readFileSync("{chat_js}", "utf8"), sandbox);

        async function run() {{
          const submitPromise = elements["#chat-form"].listeners.submit({{ preventDefault() {{}} }});
          await submitPromise;

          const text = elements["#messages"].children.map((node) => node.textContent).join("\\n");
          if (!text.includes("聊天服务暂时不可用，请稍后再试")) {{
            throw new Error(`expected server error text, got: ${{text}}`);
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


def test_chat_saves_session_id_to_local_storage_after_answer():
    chat_js = Path(__file__).resolve().parents[1] / "app" / "static" / "chat.js"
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
            this.value = "";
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

          focus() {{}}
        }}

        const elements = {{
          "#chat-form": new Element("form"),
          "#message-input": new Element("textarea"),
          "#messages": new Element("section"),
          "#send-button": new Element("button"),
        }};
        elements["#message-input"].value = "问题";
        const stored = {{}};
        const timers = [];

        const sandbox = {{
          document: {{
            querySelector: (selector) => elements[selector],
            createElement: (tag) => new Element(tag),
          }},
          fetch: async () => ({{
            ok: true,
            json: async () => ({{ answer: "回答", citations: [], session_id: "session-1" }}),
          }}),
          localStorage: {{
            getItem: (key) => stored[key] || null,
            setItem: (key, value) => {{
              stored[key] = value;
            }},
          }},
          setTimeout: (callback, milliseconds) => {{
            timers.push({{ callback, milliseconds }});
          }},
          JSON,
          Error,
          encodeURIComponent,
        }};

        vm.runInNewContext(fs.readFileSync("{chat_js}", "utf8"), sandbox);

        async function run() {{
          const submitPromise = elements["#chat-form"].listeners.submit({{ preventDefault() {{}} }});
          await Promise.resolve();
          await Promise.resolve();
          timers[0].callback();
          await submitPromise;

          if (stored.ragdemoSessionId !== "session-1") {{
            throw new Error(`session id was not saved, got ${{stored.ragdemoSessionId}}`);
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


def test_chat_restores_saved_session_history_on_load():
    chat_js = Path(__file__).resolve().parents[1] / "app" / "static" / "chat.js"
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
            this.value = "";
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

          focus() {{}}
        }}

        const elements = {{
          "#chat-form": new Element("form"),
          "#message-input": new Element("textarea"),
          "#messages": new Element("section"),
          "#send-button": new Element("button"),
        }};
        const requestedUrls = [];

        const sandbox = {{
          document: {{
            querySelector: (selector) => elements[selector],
            createElement: (tag) => new Element(tag),
          }},
          fetch: async (url) => {{
            requestedUrls.push(url);
            if (url === "/api/chat/sessions") {{
              return {{
                ok: true,
                json: async () => ({{ sessions: [] }}),
              }};
            }}
            return {{
              ok: true,
              json: async () => ({{
                messages: [
                  {{ role: "user", content: "历史问题", citations: [] }},
                  {{ role: "assistant", content: "历史回答", citations: [] }},
                ],
              }}),
            }};
          }},
          localStorage: {{
            getItem: (key) => key === "ragdemoSessionId" ? "session-1" : null,
            setItem: () => {{}},
          }},
          setTimeout,
          JSON,
          Error,
          encodeURIComponent,
        }};

        vm.runInNewContext(fs.readFileSync("{chat_js}", "utf8"), sandbox);

        async function run() {{
          await Promise.resolve();
          await Promise.resolve();
          await Promise.resolve();
          await Promise.resolve();
          await new Promise((resolve) => setTimeout(resolve, 0));

          if (!requestedUrls.includes("/api/chat/history?session_id=session-1")) {{
            throw new Error(`history endpoint was not requested, got ${{requestedUrls.join(",")}}`);
          }}
          const text = elements["#messages"].children.map((node) => node.textContent).join("\\n");
          if (!text.includes("历史问题") || !text.includes("历史回答")) {{
            throw new Error(`saved history was not rendered: ${{text}}`);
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


def test_chat_loads_session_history_list_on_startup():
    chat_js = Path(__file__).resolve().parents[1] / "app" / "static" / "chat.js"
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
            this.value = "";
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

          focus() {{}}
        }}

        const elements = {{
          "#chat-form": new Element("form"),
          "#message-input": new Element("textarea"),
          "#messages": new Element("section"),
          "#send-button": new Element("button"),
          "#new-session-button": new Element("button"),
          "#session-list": new Element("nav"),
        }};
        const requestedUrls = [];

        const sandbox = {{
          document: {{
            querySelector: (selector) => elements[selector],
            createElement: (tag) => new Element(tag),
          }},
          fetch: async (url) => {{
            requestedUrls.push(url);
            return {{
              ok: true,
              json: async () => ({{
                sessions: [{{ id: "session-1", title: "第一轮问题", message_count: 2 }}],
              }}),
            }};
          }},
          localStorage: {{
            getItem: () => null,
            setItem: () => {{}},
          }},
          setTimeout,
          JSON,
          Error,
          encodeURIComponent,
        }};

        vm.runInNewContext(fs.readFileSync("{chat_js}", "utf8"), sandbox);

        async function run() {{
          await new Promise((resolve) => setTimeout(resolve, 0));
          if (!requestedUrls.includes("/api/chat/sessions")) {{
            throw new Error(`session list endpoint was not requested: ${{requestedUrls.join(",")}}`);
          }}
          const listText = elements["#session-list"].textContent;
          if (!listText.includes("第一轮问题")) {{
            throw new Error(`session list was not rendered: ${{listText}}`);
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


def test_new_session_clears_current_session_and_messages():
    chat_js = Path(__file__).resolve().parents[1] / "app" / "static" / "chat.js"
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
            this.value = "";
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

          focus() {{
            this.focused = true;
          }}
        }}

        const elements = {{
          "#chat-form": new Element("form"),
          "#message-input": new Element("textarea"),
          "#messages": new Element("section"),
          "#send-button": new Element("button"),
          "#new-session-button": new Element("button"),
          "#session-list": new Element("nav"),
        }};
        elements["#messages"].appendChild(new Element("article"));
        const removed = [];

        const sandbox = {{
          document: {{
            querySelector: (selector) => elements[selector],
            createElement: (tag) => new Element(tag),
          }},
          fetch: async () => ({{ ok: true, json: async () => ({{ sessions: [] }}) }}),
          localStorage: {{
            getItem: () => "session-1",
            setItem: () => {{}},
            removeItem: (key) => removed.push(key),
          }},
          setTimeout,
          JSON,
          Error,
          encodeURIComponent,
        }};

        vm.runInNewContext(fs.readFileSync("{chat_js}", "utf8"), sandbox);

        async function run() {{
          await new Promise((resolve) => setTimeout(resolve, 0));
          elements["#new-session-button"].listeners.click();

          if (!removed.includes("ragdemoSessionId")) {{
            throw new Error("saved session id was not removed");
          }}
          if (elements["#messages"].children.length !== 0) {{
            throw new Error("messages were not cleared");
          }}
          if (!elements["#message-input"].focused) {{
            throw new Error("input was not focused");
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


def test_chat_template_cache_busts_static_javascript():
    template = Path(__file__).resolve().parents[1] / "app" / "templates" / "chat.html"

    assert "/static/chat.js?v=" in template.read_text()


def test_chat_template_cache_busts_static_stylesheet():
    template = Path(__file__).resolve().parents[1] / "app" / "templates" / "chat.html"

    assert "/static/app.css?v=" in template.read_text()


def test_chat_template_includes_session_history_controls():
    template = Path(__file__).resolve().parents[1] / "app" / "templates" / "chat.html"
    text = template.read_text()

    assert 'id="new-session-button"' in text
    assert 'id="session-list"' in text
    assert "New Session" in text


def test_chat_template_opens_usage_in_new_tab():
    template = Path(__file__).resolve().parents[1] / "app" / "templates" / "chat.html"
    text = template.read_text()

    assert 'href="/usage" target="_blank" rel="noreferrer"' in text


def test_chat_composer_uses_narrow_input_box():
    root = Path(__file__).resolve().parents[1]
    template = (root / "app" / "templates" / "chat.html").read_text()
    css = (root / "app" / "static" / "app.css").read_text()

    assert 'id="message-input" rows="2"' in template
    assert "grid-template-columns: minmax(260px, 720px) auto;" in css
    assert "justify-content: center;" in css
    assert "padding: 16px clamp(16px, 4vw, 44px) 24px;" in css
    assert "height: 40px;" not in css
