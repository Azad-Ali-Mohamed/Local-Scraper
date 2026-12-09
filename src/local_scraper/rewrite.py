"""Rewrite HTML/CSS so mirrored files work offline."""

from __future__ import annotations

from pathlib import Path
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from local_scraper.frontier import normalize_url


_ATTRS = ("href", "src")


def _relative(from_file: Path, to_file: Path) -> str:
    return Path(to_file).resolve().relative_to(from_file.parent.resolve()).as_posix()


def rewrite(path: Path, page_url: str, url_to_path: dict[str, Path]) -> None:
    if path.suffix.lower() not in {".html", ".htm"}:
        return
    soup = BeautifulSoup(path.read_bytes(), "lxml")
    changed = False
    for tag in soup.find_all(True):
        for attr in _ATTRS:
            raw = tag.get(attr)
            if not raw or not isinstance(raw, str):
                continue
            absolute = normalize_url(urljoin(page_url, raw))
            dest = url_to_path.get(absolute)
            if dest is None:
                continue
            tag[attr] = _relative(path, dest)
            changed = True
    if changed:
        path.write_text(str(soup), encoding="utf-8")
