"""HTTP fetch. No parsing."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class FetchResult:
    url: str
    status: int
    content_type: str
    body: bytes
    final_url: str


class Fetcher:
    def fetch(self, url: str) -> FetchResult:
        raise NotImplementedError("Fetcher lands with the first crawl loop")
