from __future__ import annotations

from sqlalchemy import delete, func, select, update
from sqlalchemy.orm import Session

from app.models import Chunk, Document
from app.rag.chunking import chunk_document
from app.rag.embeddings import EmbeddingProvider


def estimate_tokens(text: str) -> int:
    return max(1, len(text) // 2)


def index_documents(session: Session, embeddings: EmbeddingProvider, limit: int | None = None) -> dict[str, int]:
    query = select(Document).order_by(Document.id)
    if limit:
        query = query.limit(limit)
    documents = list(session.scalars(query))
    stats = {"documents": len(documents), "chunks": 0}
    for document in documents:
        session.execute(delete(Chunk).where(Chunk.document_id == document.id))
        chunks = chunk_document(
            title=document.title,
            category=document.category,
            published_date=str(document.published_date) if document.published_date else None,
            content=document.content,
        )
        vectors = embeddings.embed_texts(chunks) if chunks else []
        for index, (text, vector) in enumerate(zip(chunks, vectors)):
            session.add(
                Chunk(
                    document_id=document.id,
                    chunk_index=index,
                    text=text,
                    token_estimate=estimate_tokens(text),
                    embedding=vector,
                )
            )
            stats["chunks"] += 1
        session.flush()
        session.execute(
            update(Chunk)
            .where(Chunk.document_id == document.id)
            .values(tsv=func.to_tsvector("simple", Chunk.text))
        )
        session.commit()
    return stats
