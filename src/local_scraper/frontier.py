"""URL queue, seen set, and crawl policy. Implementation comes next."""

from __future__ import annotations

from dataclasses import dataclass
from urllib.parse import urlparse, urlunparse


@dataclass(frozen=True)
class QueuedUrl:
    url: str
    depth: int
    kind: str  # html | css | img | font | script | other


def normalize_url(url: str) -> str:
    parsed = urlparse(url)
    scheme = parsed.scheme.lower()
    host = (parsed.hostname or "").lower()
    if not scheme or not host:
        return url
    port = parsed.port
    netloc = host
    if port and not (scheme == "http" and port == 80) and not (scheme == "https" and port == 443):
        netloc = f"{host}:{port}"
    path = parsed.path or "/"
    return urlunparse((scheme, netloc, path, "", parsed.query, ""))


class Frontier:
    """Decides which URLs may be crawled. Backed by Job sqlite in the full impl."""

    def __init__(self) -> None:
        self._seen: set[str] = set()
        self._queue: list[QueuedUrl] = []

    def seed(self, url: str) -> None:
        self.enqueue(QueuedUrl(url=normalize_url(url), depth=0, kind="html"))

    def enqueue(self, item: QueuedUrl) -> bool:
        url = normalize_url(item.url)
        if url in self._seen:
            return False
        self._seen.add(url)
        self._queue.append(QueuedUrl(url=url, depth=item.depth, kind=item.kind))
        return True

    def mark_seen(self, url: str) -> None:
        self._seen.add(normalize_url(url))

    def push(self, item: QueuedUrl) -> None:
        url = normalize_url(item.url)
        self._seen.add(url)
        self._queue.append(QueuedUrl(url=url, depth=item.depth, kind=item.kind))

    def next(self) -> QueuedUrl | None:
        if not self._queue:
            return None
        return self._queue.pop(0)
