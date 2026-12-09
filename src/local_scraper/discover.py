"""Walk HTML links and list same-host pages the user can copy."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from threading import Event
from urllib.parse import urlparse

from bs4 import BeautifulSoup

from local_scraper.extract import extract
from local_scraper.fetcher import Fetcher
from local_scraper.frontier import Frontier, QueuedUrl, normalize_url


@dataclass(frozen=True)
class DiscoveredPage:
    url: str
    path: str
    depth: int
    title: str
    parent: str | None
    kind: str = "html"


def _same_origin(a: str, b: str) -> bool:
    pa, pb = urlparse(a), urlparse(b)
    return pa.scheme == pb.scheme and pa.hostname == pb.hostname and pa.port == pb.port


def _title(body: bytes, path: str) -> str:
    soup = BeautifulSoup(body, "lxml")
    if soup.title and soup.title.string:
        return soup.title.string.strip()
    return path or "/"


def discover(
    start_url: str,
    max_depth: int = 2,
    *,
    timeout_s: float = 20.0,
    cancel: Event | None = None,
    on_page: Callable[[DiscoveredPage], None] | None = None,
    on_fetch: Callable[[str], None] | None = None,
    known: list[DiscoveredPage] | None = None,
) -> list[DiscoveredPage]:
    start = normalize_url(start_url)
    fetcher = Fetcher(timeout_s=timeout_s)
    frontier = Frontier()
    pages: list[DiscoveredPage] = list(known or [])
    known_urls = {p.url for p in pages}
    parent_of: dict[str, str | None] = {start: None}
    for p in pages:
        parent_of[p.url] = p.parent
        frontier.mark_seen(p.url)
    if known:
        for p in pages:
            if p.depth < max_depth:
                frontier.push(QueuedUrl(url=p.url, depth=p.depth, kind="html"))
    else:
        frontier.seed(start)
    try:
        while item := frontier.next():
            if cancel is not None and cancel.is_set():
                break
            if item.kind != "html" or item.depth > max_depth:
                continue
            if on_fetch is not None:
                on_fetch(item.url)
            try:
                result = fetcher.fetch(item.url)
            except Exception:
                continue
            if result.status >= 400:
                continue
            ctype = result.content_type.lower()
            if "html" not in ctype and item.depth == 0:
                # still record the start URL if it is HTML-ish
                pass
            if "html" not in ctype:
                continue
            path = urlparse(result.final_url).path or "/"
            page = DiscoveredPage(
                url=normalize_url(result.final_url),
                path=path,
                depth=item.depth,
                title=_title(result.body, path),
                parent=parent_of.get(item.url),
            )
            if page.url not in known_urls:
                pages.append(page)
                known_urls.add(page.url)
                if on_page is not None:
                    on_page(page)
            if item.depth >= max_depth:
                continue
            for found in extract(result.body, result.content_type, result.final_url):
                if found.kind != "html":
                    continue
                if not _same_origin(start, found.url):
                    continue
                child = QueuedUrl(url=found.url, depth=item.depth + 1, kind="html")
                if frontier.enqueue(child):
                    parent_of[normalize_url(found.url)] = normalize_url(result.final_url)
    finally:
        fetcher.close()
    return pages
