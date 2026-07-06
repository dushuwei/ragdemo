from __future__ import annotations

from typing import Protocol

from sqlalchemy import select
from sqlalchemy.orm import sessionmaker

from app.db import SessionLocal
from app.models import ChatMessage, ChatSession


class HistoryStore(Protocol):
    def save_turn(self, *, session_id: str, question: str, answer: str, citations: list[dict[str, str]]) -> None:
        ...

    def get_messages(self, session_id: str) -> list[dict]:
        ...

    def list_sessions(self) -> list[dict]:
        ...


class NoopHistoryStore:
    def save_turn(self, *, session_id: str, question: str, answer: str, citations: list[dict[str, str]]) -> None:
        del session_id, question, answer, citations

    def get_messages(self, session_id: str) -> list[dict]:
        del session_id
        return []

    def list_sessions(self) -> list[dict]:
        return []


class DbHistoryStore:
    def __init__(self, session_factory: sessionmaker = SessionLocal):
        self.session_factory = session_factory

    def save_turn(self, *, session_id: str, question: str, answer: str, citations: list[dict[str, str]]) -> None:
        with self.session_factory() as session:
            if session.get(ChatSession, session_id) is None:
                session.add(ChatSession(id=session_id))
                session.flush()
            session.add(ChatMessage(session_id=session_id, role="user", content=question, citations=[]))
            session.add(
                ChatMessage(
                    session_id=session_id,
                    role="assistant",
                    content=answer,
                    citations=citations,
                )
            )
            session.commit()

    def get_messages(self, session_id: str) -> list[dict]:
        with self.session_factory() as session:
            rows = session.scalars(
                select(ChatMessage).where(ChatMessage.session_id == session_id).order_by(ChatMessage.id)
            ).all()
            return [
                {
                    "role": row.role,
                    "content": row.content,
                    "citations": row.citations or [],
                }
                for row in rows
            ]

    def list_sessions(self) -> list[dict]:
        with self.session_factory() as session:
            rows = session.scalars(select(ChatSession).order_by(ChatSession.created_at.desc())).all()
            summaries = []
            for chat_session in rows:
                messages = session.scalars(
                    select(ChatMessage).where(ChatMessage.session_id == chat_session.id).order_by(ChatMessage.id)
                ).all()
                first_user_message = next((item for item in messages if item.role == "user"), None)
                title = first_user_message.content.strip().splitlines()[0] if first_user_message else "新会话"
                updated_at = messages[-1].created_at if messages else chat_session.created_at
                summaries.append(
                    {
                        "id": chat_session.id,
                        "title": title[:48],
                        "message_count": len(messages),
                        "updated_at": updated_at.isoformat() if updated_at else None,
                    }
                )
            return summaries
