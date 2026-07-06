from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.config import get_settings
from app.db import configure_session, SessionLocal
from app.rag.embeddings import HashEmbeddingProvider, OpenAIEmbeddingProvider, SentenceTransformerEmbeddingProvider
from app.rag.indexer import index_documents


def build_embeddings():
    settings = get_settings()
    if settings.embedding_provider == "openai_compatible":
        return OpenAIEmbeddingProvider(
            api_key=settings.embedding_api_key,
            base_url=settings.embedding_base_url,
            model=settings.embedding_model,
        )
    if settings.embedding_provider == "sentence_transformers":
        return SentenceTransformerEmbeddingProvider(settings.embedding_model)
    return HashEmbeddingProvider(settings.embedding_dim)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit", type=int)
    args = parser.parse_args()
    configure_session()
    with SessionLocal() as session:
        stats = index_documents(session, build_embeddings(), args.limit)
    print(stats)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
