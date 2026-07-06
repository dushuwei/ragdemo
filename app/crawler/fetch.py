from __future__ import annotations

import time
from dataclasses import dataclass

import httpx
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential


@dataclass
class PoliteFetcher:
    user_agent: str
    delay_seconds: float = 0.75
    last_request_at: float = 0.0

    def _wait(self) -> None:
        elapsed = time.monotonic() - self.last_request_at
        if elapsed < self.delay_seconds:
            time.sleep(self.delay_seconds - elapsed)

    @retry(
        retry=retry_if_exception_type(httpx.HTTPError),
        wait=wait_exponential(multiplier=0.5, min=0.5, max=8),
        stop=stop_after_attempt(2),
        reraise=True,
    )
    def fetch(self, url: str) -> str:
        self._wait()
        with httpx.Client(
            headers={"User-Agent": self.user_agent},
            follow_redirects=True,
            timeout=8,
        ) as client:
            response = client.get(url)
            self.last_request_at = time.monotonic()
            response.raise_for_status()
            response.encoding = response.encoding or "utf-8"
            return response.text
