from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from typing import Protocol


NO_EVIDENCE_ANSWER = "当前索引语料中没有找到足够证据回答该问题。"


@dataclass
class RagAnswer:
    answer: str
    citations: list[dict[str, str]] = field(default_factory=list)
    session_id: str = field(default_factory=lambda: str(uuid.uuid4()))


class Retriever(Protocol):
    def search(self, query: str, limit: int = 6):
        ...


class Generator(Protocol):
    def generate(self, question: str, contexts):
        ...


class RagService:
    def __init__(self, retriever: Retriever, generator: Generator, min_score: float = 0.0):
        self.retriever = retriever
        self.generator = generator
        self.min_score = min_score

    def answer(self, message: str, session_id: str | None = None) -> RagAnswer:
        contexts = self.retriever.search(message, limit=6)
        if not contexts or max(float(getattr(item, "score", 0.0)) for item in contexts) < self.min_score:
            return RagAnswer(answer=NO_EVIDENCE_ANSWER, citations=[], session_id=session_id or str(uuid.uuid4()))
        answer = self.generator.generate(message, contexts)
        if session_id:
            answer.session_id = session_id
        return answer
