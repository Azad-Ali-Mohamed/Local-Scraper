"""Discover URLs in HTML and CSS. No JS execution."""

from __future__ import annotations

from dataclasses import dataclass
from urllib.parse import urldefrag, urljoin

from bs4 import BeautifulSoup

from local_scraper.frontier import normalize_url


@dataclass(frozen=True)
class FoundUrl:
    url: str
    kind: str


_PAGE_RELS = {"alternate", "author", "canonical", "next", "prev", "search"}
_CSS_RELS = {"stylesheet", "preload"}
_ICON_RELS = {"icon", "shortcut icon", "apple-touch-icon"}


def _clean(url: str, base_url: str) -> str | None:
    if not url or url.startswith(("data:", "javascript:", "mailto:", "tel:")):
        return None
    absolute = urljoin(base_url, url.strip())
    absolute, _frag = urldefrag(absolute)
    if not absolute.startswith(("http://", "https://")):
        return None
    return normalize_url(absolute)


def extract(body: bytes, content_type: str, base_url: str) -> list[FoundUrl]:
    ctype = (content_type or "").split(";")[0].strip().lower()
    if "html" in ctype or ctype == "":
        return _extract_html(body, base_url)
    if "css" in ctype:
        return _extract_css(body, base_url)
    return []


def _extract_html(body: bytes, base_url: str) -> list[FoundUrl]:
    soup = BeautifulSoup(body, "lxml")
    found: list[FoundUrl] = []
    seen: set[tuple[str, str]] = set()

    def add(raw: str | None, kind: str) -> None:
        if not raw:
            return
        url = _clean(raw, base_url)
        if not url:
            return
        key = (url, kind)
        if key in seen:
            return
        seen.add(key)
        found.append(FoundUrl(url=url, kind=kind))

    for a in soup.find_all("a", href=True):
        add(a.get("href"), "html")
    for link in soup.find_all("link", href=True):
        rels = {r.lower() for r in (link.get("rel") or [])}
        href = link.get("href")
        if rels & _CSS_RELS or (link.get("as") or "").lower() == "style":
            add(href, "css")
        elif rels & _ICON_RELS:
            add(href, "img")
        elif rels & _PAGE_RELS:
            add(href, "html")
        else:
            add(href, "other")
    for img in soup.find_all(["img", "source"]):
        add(img.get("src"), "img")
        srcset = img.get("srcset") or ""
        for part in srcset.split(","):
            token = part.strip().split(" ", 1)[0]
            add(token, "img")
    for tag in soup.find_all(["video", "audio"]):
        add(tag.get("src"), "other")
        add(tag.get("poster"), "img")
    for script in soup.find_all("script", src=True):
        add(script.get("src"), "script")
    return found


def _extract_css(body: bytes, base_url: str) -> list[FoundUrl]:
    text = body.decode("utf-8", errors="ignore")
    found: list[FoundUrl] = []
    seen: set[str] = set()
    # naive url(...) and @import
    import re

    for match in re.finditer(r"""url\(\s*['"]?([^'")]+)['"]?\s*\)""", text):
        url = _clean(match.group(1), base_url)
        if url and url not in seen:
            seen.add(url)
            found.append(FoundUrl(url=url, kind="other"))
    return found
