from __future__ import annotations

import hashlib
from datetime import date
from collections import deque
from urllib.parse import urldefrag, urljoin

from bs4 import BeautifulSoup
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import Settings
from app.crawler.fetch import PoliteFetcher
from app.crawler.parse import ParsedArticle, parse_article
from app.crawler.robots import load_robots
from app.crawler.sitemap import same_host
from app.models import Document


SKIP_EXTENSIONS = (
    ".jpg",
    ".jpeg",
    ".png",
    ".gif",
    ".webp",
    ".pdf",
    ".doc",
    ".docx",
    ".xls",
    ".xlsx",
    ".zip",
    ".rar",
)


def content_hash(content: str) -> str:
    return hashlib.sha256(content.encode("utf-8")).hexdigest()


def _parse_date(value: str | None):
    if not value:
        return None
    return date.fromisoformat(value)


def upsert_article(session: Session, article: ParsedArticle) -> bool:
    digest = content_hash(article.content)
    existing = session.scalar(select(Document).where(Document.url == article.url))
    if existing and existing.content_hash == digest:
        return False
    if existing:
        existing.title = article.title
        existing.category = article.category
        existing.published_date = _parse_date(article.published_date)
        existing.summary = article.summary
        existing.content = article.content
        existing.content_hash = digest
    else:
        session.add(
            Document(
                url=article.url,
                title=article.title,
                category=article.category,
                published_date=_parse_date(article.published_date),
                summary=article.summary,
                content=article.content,
                content_hash=digest,
            )
        )
    return True


def crawl(settings: Settings, session: Session, max_pages: int | None = None) -> dict[str, int]:
    fetcher = PoliteFetcher(settings.crawl_user_agent, settings.crawl_rate_limit_seconds)
    robots = load_robots(settings.target_site, settings.crawl_user_agent)
    limit = max_pages or settings.crawl_max_pages
    queue = deque([settings.target_site])
    seen: set[str] = set()
    stats = {"seen": 0, "parsed": 0, "changed": 0, "failed": 0}

    while queue and stats["seen"] < limit:
        url = queue.popleft()
        url, _ = urldefrag(url)
        if url in seen or not same_host(url, settings.target_site):
            continue
        if url.lower().endswith(SKIP_EXTENSIONS):
            continue
        seen.add(url)
        if robots and not robots.can_fetch(settings.crawl_user_agent, url):
            continue
        stats["seen"] += 1
        try:
            html = fetcher.fetch(url)
            article = parse_article(html, url)
            if article:
                stats["parsed"] += 1
                if upsert_article(session, article):
                    stats["changed"] += 1
                    session.commit()

            soup = BeautifulSoup(html, "lxml")
            links = []
            for anchor in soup.find_all("a", href=True):
                absolute = urldefrag(urljoin(url, anchor["href"]))[0]
                if same_host(absolute, settings.target_site) and absolute not in seen:
                    links.append(absolute)
            for link in sorted(set(links)):
                queue.append(link)
            if stats["seen"] % 25 == 0:
                print(stats, flush=True)
        except Exception:
            session.rollback()
            stats["failed"] += 1
    return stats
