from __future__ import annotations

import re
from dataclasses import dataclass
from urllib.parse import urljoin

from bs4 import BeautifulSoup
from readability import Document


DATE_RE = re.compile(r"(20\d{2}|19\d{2})[-/.年](\d{1,2})[-/.月](\d{1,2})")
CATEGORIES = ("新闻动态", "学生动态", "学院风采", "科研成果", "招聘信息", "通知公告", "师资队伍")


@dataclass(frozen=True)
class ParsedArticle:
    url: str
    title: str
    category: str | None
    published_date: str | None
    summary: str | None
    content: str
    image_urls: list[str]


def normalize_text(text: str) -> str:
    lines = [re.sub(r"\s+", " ", line).strip() for line in text.splitlines()]
    return "\n".join(line for line in lines if line)


def _extract_date(text: str) -> str | None:
    match = DATE_RE.search(text)
    if not match:
        return None
    year, month, day = match.groups()
    return f"{int(year):04d}-{int(month):02d}-{int(day):02d}"


def _extract_category(text: str) -> str | None:
    for category in CATEGORIES:
        if category in text:
            return category
    return None


def _main_container(soup: BeautifulSoup) -> BeautifulSoup:
    for selector in ("article", ".article", ".content", ".v_news_content", "#vsb_content", ".main"):
        node = soup.select_one(selector)
        if node:
            return node
    try:
        readable = Document(str(soup)).summary(html_partial=True)
        return BeautifulSoup(readable, "lxml")
    except Exception:
        return soup


def parse_article(html: str, url: str) -> ParsedArticle | None:
    soup = BeautifulSoup(html, "lxml")
    for tag in soup(["script", "style", "nav", "footer", "header", "aside"]):
        tag.decompose()

    page_text = normalize_text(soup.get_text("\n"))
    container = _main_container(soup)
    title_node = container.find(["h1", "h2"]) or soup.find(["h1", "h2", "title"])
    title = normalize_text(title_node.get_text(" ")) if title_node else ""
    if title.endswith("-清华大学软件学院"):
        title = title.removesuffix("-清华大学软件学院").strip()

    content_parts = []
    for node in container.find_all(["p", "div"], recursive=True):
        text = normalize_text(node.get_text(" "))
        if text and text != title and text not in content_parts:
            content_parts.append(text)
    content = normalize_text("\n".join(content_parts)) or normalize_text(container.get_text("\n"))

    has_article_signals = bool(title and (_extract_date(page_text) or _extract_category(page_text)))
    if len(content) < 80 and not has_article_signals and "教师" not in page_text and "教授" not in page_text:
        return None

    image_urls = []
    for image in container.find_all("img"):
        src = image.get("src")
        if src:
            image_urls.append(urljoin(url, src))

    return ParsedArticle(
        url=url,
        title=title or "未命名页面",
        category=_extract_category(page_text),
        published_date=_extract_date(page_text),
        summary=content[:180] if content else None,
        content=content,
        image_urls=image_urls,
    )
