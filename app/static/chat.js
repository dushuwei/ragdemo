const form = document.querySelector("#chat-form");
const input = document.querySelector("#message-input");
const messages = document.querySelector("#messages");
const sendButton = document.querySelector("#send-button");
const newSessionButton = document.querySelector("#new-session-button");
const sessionList = document.querySelector("#session-list");
const minimumThinkingMs = 500;
const sessionStorageKey = "ragdemoSessionId";
const genericChatError = "聊天服务暂时不可用，请稍后再试";
let sessionId = null;
let latestSessions = [];

function wait(milliseconds) {
  return new Promise((resolve) => setTimeout(resolve, milliseconds));
}

function loadSavedSessionId() {
  if (typeof localStorage === "undefined") return null;
  try {
    return localStorage.getItem(sessionStorageKey);
  } catch {
    return null;
  }
}

function saveSessionId(value) {
  if (typeof localStorage === "undefined" || !value) return;
  try {
    localStorage.setItem(sessionStorageKey, value);
  } catch {
    // Ignore storage failures so private-mode browsers can still chat.
  }
}

function removeSavedSessionId() {
  if (typeof localStorage === "undefined") return;
  try {
    localStorage.removeItem(sessionStorageKey);
  } catch {
    // Ignore storage failures so private-mode browsers can still chat.
  }
}

function setMessageContent(node, text, citations = []) {
  node.textContent = text;
  if (citations.length) {
    const list = document.createElement("div");
    list.className = "citations";
    citations.forEach((citation) => {
      const link = document.createElement("a");
      link.href = citation.url;
      link.target = "_blank";
      link.rel = "noreferrer";
      link.textContent = citation.title || citation.url;
      list.appendChild(link);
    });
    node.appendChild(list);
  }
  messages.scrollTop = messages.scrollHeight;
}

function appendMessage(role, text, citations = []) {
  const node = document.createElement("article");
  node.className = `message ${role}`;
  setMessageContent(node, text, citations);
  messages.appendChild(node);
  messages.scrollTop = messages.scrollHeight;
  return node;
}

async function readErrorMessage(response) {
  try {
    const text = await response.text();
    if (text && text.trim()) {
      try {
        const payload = JSON.parse(text);
        if (payload && typeof payload.error === "string" && payload.error.trim()) {
          return payload.error;
        }
      } catch {
        // Not JSON, fall back to a generic message.
      }
    }
  } catch {
    // Ignore read failures.
  }
  return genericChatError;
}

function renderSessionList(sessions) {
  if (!sessionList) return;
  latestSessions = sessions;
  sessionList.textContent = "";
  if (!sessions.length) {
    const empty = document.createElement("p");
    empty.className = "session-empty";
    empty.textContent = "暂无历史会话";
    sessionList.appendChild(empty);
    return;
  }
  sessions.forEach((item) => {
    const button = document.createElement("button");
    button.type = "button";
    button.className = item.id === sessionId ? "session-item active" : "session-item";
    const title = document.createElement("span");
    title.className = "session-title";
    title.textContent = item.title || "未命名会话";
    const meta = document.createElement("span");
    meta.className = "session-meta";
    meta.textContent = `${item.message_count || 0} messages`;
    button.appendChild(title);
    button.appendChild(meta);
    button.addEventListener("click", () => {
      restoreSessionHistory(item.id);
    });
    sessionList.appendChild(button);
  });
}

async function loadSessionList() {
  if (!sessionList) return;
  try {
    const response = await fetch("/api/chat/sessions");
    if (!response.ok) return;
    const payload = await response.json();
    renderSessionList(payload.sessions || []);
  } catch {
    renderSessionList([]);
  }
}

async function restoreSessionHistory(savedSessionId = loadSavedSessionId()) {
  if (!savedSessionId) return;
  sessionId = savedSessionId;
  saveSessionId(sessionId);
  try {
    const response = await fetch(`/api/chat/history?session_id=${encodeURIComponent(savedSessionId)}`);
    if (!response.ok) return;
    const payload = await response.json();
    messages.textContent = "";
    (payload.messages || []).forEach((message) => {
      appendMessage(message.role, message.content, message.citations || []);
    });
    renderSessionList(latestSessions);
  } catch {
    // History restore is best-effort; sending a new message still works.
  }
}

restoreSessionHistory();
loadSessionList();

if (newSessionButton) {
  newSessionButton.addEventListener("click", () => {
    sessionId = null;
    removeSavedSessionId();
    messages.textContent = "";
    renderSessionList(latestSessions);
    input.focus();
  });
}

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  const message = input.value.trim();
  if (!message) return;
  appendMessage("user", message);
  input.value = "";
  sendButton.disabled = true;
  const thinkingMessage = appendMessage("assistant", "Thinking...");
  const thinkingDelay = wait(minimumThinkingMs);
  try {
    const response = await fetch("/api/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ message, session_id: sessionId }),
    });
    if (!response.ok) {
      throw new Error(await readErrorMessage(response));
    }
    const payload = await response.json();
    sessionId = payload.session_id;
    saveSessionId(sessionId);
    await thinkingDelay;
    setMessageContent(thinkingMessage, payload.answer, payload.citations || []);
    loadSessionList();
  } catch (error) {
    await thinkingDelay;
    setMessageContent(thinkingMessage, error.message);
  } finally {
    sendButton.disabled = false;
    input.focus();
  }
});
