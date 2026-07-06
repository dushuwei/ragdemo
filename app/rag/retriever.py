from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Iterable, Sequence

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.rag.embeddings import EmbeddingProvider


TITLE_RE = re.compile(r"[《']([^》']+)[》']")
TOKEN_RE = re.compile(r"[\u4e00-\u9fff]{2,}|[A-Za-z0-9]{2,}")
LISTING_URL_RE = re.compile(r"/(?:xwdt|xsdt|xyfc|kycg|zpxx)(?:/\d+)?\.htm$")
CATEGORY_TITLES = {"新闻动态", "学生动态", "学院风采", "科研成果", "招聘信息", "通知公告"}
QUERY_STOP_TERMS = {
    "什么",
    "哪些",
    "哪里",
    "是谁",
    "的是",
    "获得",
    "获奖",
    "说明",
    "介绍",
    "提供",
    "软件",
    "学院",
}
QUERY_STOP_PHRASES = sorted(QUERY_STOP_TERMS | {"谁", "的"}, key=len, reverse=True)
CHINESE_TERM_MARKERS = ("奖学金", "学者", "博士生", "本科生", "研究生", "教授", "论坛", "大会", "会议", "活动", "计划")


@dataclass
class RetrievalResult:
    chunk_id: int
    document_id: int
    title: str
    url: str
    text: str
    score: float
    category: str | None = None
    published_date: str | None = None


def reciprocal_rank_fusion(result_sets: Sequence[Sequence[RetrievalResult]], limit: int = 6, k: int = 60) -> list[RetrievalResult]:
    by_document: dict[int, RetrievalResult] = {}
    scores: dict[int, float] = {}

    for results in result_sets:
        for rank, result in enumerate(results, start=1):
            scores[result.document_id] = scores.get(result.document_id, 0.0) + 1.0 / (k + rank)
            if result.document_id not in by_document or result.score > by_document[result.document_id].score:
                by_document[result.document_id] = result

    fused = []
    for document_id, result in by_document.items():
        fused.append(
            RetrievalResult(
                chunk_id=result.chunk_id,
                document_id=result.document_id,
                title=result.title,
                url=result.url,
                text=result.text,
                score=scores[document_id],
                category=result.category,
                published_date=result.published_date,
            )
        )
    return sorted(fused, key=lambda item: item.score, reverse=True)[:limit]


def quoted_title(query: str) -> str | None:
    match = TITLE_RE.search(query)
    return match.group(1).strip() if match else None


def normalize_text(value: str) -> str:
    value = value.lower()
    value = re.sub(r"\s+", "", value)
    return value


def tokenize(value: str) -> set[str]:
    return {token.lower() for token in TOKEN_RE.findall(value)}


def keyword_terms(query: str) -> list[str]:
    terms: set[str] = set()
    for token in TOKEN_RE.findall(query):
        token = token.lower()
        if re.fullmatch(r"[\u4e00-\u9fff]+", token):
            for stop_phrase in QUERY_STOP_PHRASES:
                token = token.replace(stop_phrase, " ")
            for segment in re.findall(r"[\u4e00-\u9fff]{2,}", token):
                if segment not in QUERY_STOP_TERMS:
                    terms.add(segment)
                marker_found = False
                for marker in CHINESE_TERM_MARKERS:
                    if marker not in segment:
                        continue
                    marker_found = True
                    terms.add(marker)
                    before, _, after = segment.partition(marker)
                    for piece in (before, after):
                        if 2 <= len(piece) <= 8 and piece not in QUERY_STOP_TERMS:
                            terms.add(piece)
                    if 2 <= len(before) <= 8:
                        terms.add(f"{before}{marker}")
                if not marker_found:
                    for size in (2, 3):
                        for index in range(0, max(len(segment) - size + 1, 0)):
                            term = segment[index : index + size]
                            if term not in QUERY_STOP_TERMS:
                                terms.add(term)
        elif token not in QUERY_STOP_TERMS:
            terms.add(token)
    return sorted(terms, key=lambda item: (len(item) > 3, -len(item), item))[:24]


def text_term_overlap(query: str, text: str) -> float:
    terms = keyword_terms(query)
    target = normalize_text(text)
    score = 0.0
    for term in terms:
        if term in target:
            score += min(len(term), 4) / 4
    return score / max(len(terms), 1)


def lexical_overlap(query: str, title: str, url: str = "") -> float:
    query_tokens = tokenize(query)
    target_tokens = tokenize(f"{title} {url}")
    if not query_tokens or not target_tokens:
        return 0.0
    return len(query_tokens & target_tokens) / len(query_tokens | target_tokens)


def exact_title_bonus(query: str, title: str) -> float:
    expected = quoted_title(query)
    if expected:
        expected_norm = normalize_text(expected).rstrip(".…")
        title_norm = normalize_text(title)
        if expected_norm == title_norm or (len(expected_norm) >= 10 and title_norm.startswith(expected_norm)):
            return 1.0
    if title and normalize_text(title) in normalize_text(query) and len(title) >= 8:
        return 0.45
    return 0.0


def is_listing_page(title: str, url: str, category: str | None = None) -> bool:
    if title in CATEGORY_TITLES:
        return True
    if category and normalize_text(title) == normalize_text(category):
        return True
    return bool(LISTING_URL_RE.search(url))


def rerank_results(query: str, results: Sequence[RetrievalResult], limit: int = 6) -> list[RetrievalResult]:
    reranked: list[RetrievalResult] = []
    for result in results:
        title_score = lexical_overlap(query, result.title, result.url)
        text_score = text_term_overlap(query, f"{result.title} {result.text}")
        exact_score = exact_title_bonus(query, result.title)
        listing_penalty = 0.08 if is_listing_page(result.title, result.url, result.category) else 0.0
        article_bonus = 0.04 if "/info/" in result.url else 0.0
        score = result.score + title_score * 0.14 + text_score * 0.24 + exact_score * 0.22 + article_bonus - listing_penalty
        reranked.append(
            RetrievalResult(
                chunk_id=result.chunk_id,
                document_id=result.document_id,
                title=result.title,
                url=result.url,
                text=result.text,
                score=score,
                category=result.category,
                published_date=result.published_date,
            )
        )
    return sorted(reranked, key=lambda item: item.score, reverse=True)[:limit]


class PgRetriever:
    def __init__(self, session: Session, embeddings: EmbeddingProvider):
        self.session = session
        self.embeddings = embeddings

    def search(self, query: str, limit: int = 6) -> list[RetrievalResult]:
        query_vector = self.embeddings.embed_query(query)
        vector_results = self._vector_search(query_vector)
        keyword_results = self._keyword_search(query)
        fused = reciprocal_rank_fusion([vector_results, keyword_results], limit=max(30, limit * 5))
        return rerank_results(query, fused, limit=limit)

    def _rows_to_results(self, rows: Iterable) -> list[RetrievalResult]:
        return [
            RetrievalResult(
                chunk_id=row.chunk_id,
                document_id=row.document_id,
                title=row.title,
                url=row.url,
                text=row.text,
                score=float(row.score),
                category=row.category,
                published_date=str(row.published_date) if row.published_date else None,
            )
            for row in rows
        ]

    def _vector_search(self, query_vector: list[float]) -> list[RetrievalResult]:
        vector_literal = "[" + ",".join(f"{value:.8f}" for value in query_vector) + "]"
        sql = text(
            """
            SELECT c.id AS chunk_id, d.id AS document_id, d.title, d.url, d.category,
                   d.published_date, c.text, 1 - (c.embedding <=> CAST(:embedding AS vector)) AS score
            FROM chunks c
            JOIN documents d ON d.id = c.document_id
            WHERE c.embedding IS NOT NULL
            ORDER BY c.embedding <=> CAST(:embedding AS vector)
            LIMIT 30
            """
        )
        return self._rows_to_results(self.session.execute(sql, {"embedding": vector_literal}))

    def _keyword_search(self, query: str) -> list[RetrievalResult]:
        title_query = quoted_title(query) or query
        terms = keyword_terms(query)
        sql = text(
            """
            WITH query_terms AS (
                SELECT unnest(CAST(:terms AS text[])) AS term
            )
            SELECT c.id AS chunk_id, d.id AS document_id, d.title, d.url, d.category,
                   d.published_date, c.text,
                   greatest(
                       ts_rank_cd(c.tsv, plainto_tsquery('simple', :query)),
                       similarity(d.title, :title_query),
                       CASE WHEN d.title ILIKE '%' || :title_query || '%' THEN 1.0 ELSE 0.0 END,
                       CASE WHEN c.text ILIKE '%' || :title_query || '%' THEN 0.7 ELSE 0.0 END
                   ) + COALESCE((
                       SELECT SUM(
                           CASE WHEN c.text ILIKE '%' || term || '%' THEN LEAST(length(term), 4)::float / 4 ELSE 0 END
                           + CASE WHEN d.title ILIKE '%' || term || '%' THEN LEAST(length(term), 4)::float / 2 ELSE 0 END
                       )
                       FROM query_terms
                   ), 0) AS score
            FROM chunks c
            JOIN documents d ON d.id = c.document_id
            WHERE c.tsv @@ plainto_tsquery('simple', :query)
               OR d.title ILIKE '%' || :query || '%'
               OR d.title ILIKE '%' || :title_query || '%'
               OR c.text ILIKE '%' || :title_query || '%'
               OR EXISTS (
                   SELECT 1 FROM query_terms
                   WHERE c.text ILIKE '%' || term || '%'
                      OR d.title ILIKE '%' || term || '%'
               )
            ORDER BY score DESC
            LIMIT 30
            """
        )
        return self._rows_to_results(self.session.execute(sql, {"query": query, "title_query": title_query, "terms": terms}))
