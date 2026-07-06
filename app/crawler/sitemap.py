from __future__ import annotations

from collections import deque
from urllib.parse import urldefrag, urljoin, urlparse

from bs4 import BeautifulSoup

from app.crawler.fetch import PoliteFetcher


PRIORITY_KEYWORDS = ("新闻动态", "学生动态", "学院风采", "科研成果", "招聘信息", "news", "info")


def same_host(url: str, base_url: str) -> bool:
    return urlparse(url).netloc == urlparse(base_url).netloc


def discover_urls(base_url: str, fetcher: PoliteFetcher, robots, max_pages: int) -> list[str]:
    seen: set[str] = set()
    queue = deque([base_url])
    ordered: list[str] = []

    while queue and len(ordered) < max_pages:
        url = queue.popleft()
        url, _ = urldefrag(url)
        if url in seen or not same_host(url, base_url):
            continue
        seen.add(url)
        if robots and not robots.can_fetch(fetcher.user_agent, url):
            continue
        ordered.append(url)
        try:
            html = fetcher.fetch(url)
        except Exception:
            continue
        soup = BeautifulSoup(html, "lxml")
        links = []
        for anchor in soup.find_all("a", href=True):
            absolute = urldefrag(urljoin(url, anchor["href"]))[0]
            if same_host(absolute, base_url) and absolute not in seen:
                label = anchor.get_text(" ", strip=True)
                score = 0 if any(keyword in label or keyword in absolute for keyword in PRIORITY_KEYWORDS) else 1
                links.append((score, absolute))
        for _, link in sorted(links):
            queue.append(link)
    return ordered
