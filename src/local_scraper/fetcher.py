"""HTTP fetch. No parsing."""

from __future__ import annotations

from dataclasses import dataclass

import httpx

DEFAULT_UA = "LocalScraper/0.1 (+https://github.com/Azad-Ali-Mohamed/Local-Scraper)"


@dataclass(frozen=True)
class FetchResult:
    url: str
    status: int
    content_type: str
    body: bytes
    final_url: str


class Fetcher:
    def __init__(self, *, timeout_s: float = 20.0, user_agent: str = DEFAULT_UA) -> None:
        self.client = httpx.Client(
            follow_redirects=True,
            timeout=timeout_s,
            headers={"User-Agent": user_agent},
        )

    def fetch(self, url: str) -> FetchResult:
        response = self.client.get(url)
        ctype = response.headers.get("content-type", "")
        return FetchResult(
            url=url,
            status=response.status_code,
            content_type=ctype,
            body=response.content,
            final_url=str(response.url),
        )

    def close(self) -> None:
        self.client.close()
