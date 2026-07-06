from __future__ import annotations

from urllib.parse import urljoin
from urllib.robotparser import RobotFileParser

import httpx


def load_robots(base_url: str, user_agent: str) -> RobotFileParser:
    parser = RobotFileParser()
    robots_url = urljoin(base_url.rstrip("/") + "/", "robots.txt")
    try:
        response = httpx.get(robots_url, headers={"User-Agent": user_agent}, timeout=10)
        parser.parse(response.text.splitlines() if response.status_code == 200 else [])
    except httpx.HTTPError:
        parser.parse([])
    return parser
