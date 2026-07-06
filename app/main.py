from __future__ import annotations

import uuid
from pathlib import Path

from fastapi import Depends, FastAPI, Form, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel

from app.auth import COOKIE_NAME, credentials_match, make_session_cookie, read_session_cookie
from app.chat_history import DbHistoryStore, NoopHistoryStore
from app.config import get_settings
from app.db import SessionLocal, configure_session
from app.rag.embeddings import HashEmbeddingProvider, OpenAIEmbeddingProvider, SentenceTransformerEmbeddingProvider
from app.rag.generator import ExtractiveGenerator, OpenAIChatGenerator
from app.rag.retriever import PgRetriever
from app.rag.service import RagAnswer
from app.usage import DbUsageStore, NoopUsageStore

BASE_DIR = Path(__file__).resolve().parent
templates = Jinja2Templates(directory=str(BASE_DIR / "templates"))


class ChatRequest(BaseModel):
    message: str
    session_id: str | None = None


class DefaultUnavailableService:
    def answer(self, message: str, session_id: str | None = None) -> RagAnswer:
        return RagAnswer(
            answer="RAG 服务尚未连接数据库索引。请先运行爬取和索引脚本。",
            citations=[],
            session_id=session_id or str(uuid.uuid4()),
        )


def build_rag_service(usage_recorder=None):
    from app.rag.service import RagService

    settings = get_settings()
    configure_session()
    session = SessionLocal()
    if settings.embedding_provider == "openai_compatible":
        embeddings = OpenAIEmbeddingProvider(
            api_key=settings.embedding_api_key,
            base_url=settings.embedding_base_url,
            model=settings.embedding_model,
        )
    elif settings.embedding_provider == "sentence_transformers":
        embeddings = SentenceTransformerEmbeddingProvider(settings.embedding_model)
    else:
        embeddings = HashEmbeddingProvider(settings.embedding_dim)

    generator = (
        OpenAIChatGenerator(
            api_key=settings.llm_api_key,
            base_url=settings.llm_base_url,
            model=settings.llm_model,
            reasoning_effort=settings.llm_reasoning_effort,
            usage_recorder=usage_recorder,
        )
        if settings.llm_api_key
        else ExtractiveGenerator()
    )
    return RagService(retriever=PgRetriever(session, embeddings), generator=generator)


def create_app(rag_service=None, history_store=None, usage_store=None) -> FastAPI:
    get_settings.cache_clear()
    settings = get_settings()
    service = rag_service
    if service is None:
        try:
            if usage_store is None:
                usage_store = DbUsageStore()
            service = build_rag_service(usage_recorder=(usage_store.record if usage_store is not None else None))
            if history_store is None:
                history_store = DbHistoryStore()
        except Exception:
            service = DefaultUnavailableService()
            if history_store is None:
                history_store = NoopHistoryStore()
            if usage_store is None:
                usage_store = NoopUsageStore()
    elif history_store is None:
        history_store = NoopHistoryStore()
        if usage_store is None:
            usage_store = NoopUsageStore()
    elif usage_store is None:
        usage_store = NoopUsageStore()
    app = FastAPI(title="THSS RAG Demo")
    app.mount("/static", StaticFiles(directory=str(BASE_DIR / "static")), name="static")

    def current_user(request: Request) -> str:
        if not settings.auth_enabled:
            return "anonymous"
        username = read_session_cookie(request, settings.session_secret)
        if not username:
            raise HTTPException(status_code=401)
        return username

    @app.get("/", include_in_schema=False)
    def index():
        return RedirectResponse("/chat", status_code=303)

    @app.get("/login", response_class=HTMLResponse)
    def login_page(request: Request):
        return templates.TemplateResponse("login.html", {"request": request, "error": None})

    @app.head("/login")
    def login_head():
        return Response(status_code=200)

    @app.post("/login")
    def login(request: Request, username: str = Form(...), password: str = Form(...)):
        if not settings.auth_enabled:
            return RedirectResponse("/chat", status_code=303)
        if not credentials_match(username, password, settings.auth_username, settings.auth_password):
            return templates.TemplateResponse(
                "login.html",
                {"request": request, "error": "用户名或密码错误"},
                status_code=401,
            )
        response = RedirectResponse("/chat", status_code=303)
        response.set_cookie(
            COOKIE_NAME,
            make_session_cookie(settings.session_secret, username),
            httponly=True,
            secure=settings.app_base_url.startswith("https://"),
            samesite="lax",
        )
        return response

    @app.post("/logout")
    def logout():
        response = RedirectResponse("/login", status_code=303)
        response.delete_cookie(COOKIE_NAME)
        return response

    @app.get("/chat", response_class=HTMLResponse)
    def chat_page(request: Request):
        if settings.auth_enabled and not read_session_cookie(request, settings.session_secret):
            return RedirectResponse("/login", status_code=303)
        return templates.TemplateResponse("chat.html", {"request": request})

    @app.get("/usage", response_class=HTMLResponse)
    def usage_page(request: Request, user: str = Depends(current_user)):
        del user
        return templates.TemplateResponse("usage.html", {"request": request})

    @app.post("/api/chat")
    def chat_api(payload: ChatRequest, user: str = Depends(current_user)):
        del user
        if not payload.message.strip():
            return JSONResponse({"error": "message is required"}, status_code=400)
        message = payload.message.strip()
        try:
            answer = service.answer(message, session_id=payload.session_id)
            history_store.save_turn(
                session_id=answer.session_id,
                question=message,
                answer=answer.answer,
                citations=answer.citations,
            )
        except Exception:
            return JSONResponse({"error": "聊天服务暂时不可用，请稍后再试"}, status_code=502)
        return {"answer": answer.answer, "citations": answer.citations, "session_id": answer.session_id}

    @app.get("/api/chat/history")
    def chat_history(session_id: str, user: str = Depends(current_user)):
        del user
        return {"messages": history_store.get_messages(session_id)}

    @app.get("/api/chat/sessions")
    def chat_sessions(user: str = Depends(current_user)):
        del user
        return {"sessions": history_store.list_sessions()}

    @app.get("/api/usage/summary")
    def usage_summary(user: str = Depends(current_user)):
        del user
        return usage_store.summary(days=7)

    @app.get("/healthz")
    def healthz():
        return {"status": "ok"}

    @app.head("/healthz")
    def healthz_head():
        return Response(status_code=200)

    return app


app = create_app()
