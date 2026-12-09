"""Copy selected pages (and optional assets) into a local folder."""

from __future__ import annotations

from pathlib import Path

from local_scraper.extract import extract
from local_scraper.fetcher import Fetcher
from local_scraper.frontier import normalize_url
from local_scraper.rewrite import rewrite
from local_scraper.store import Store


def copy_pages(urls: list[str], out_dir: Path, include_assets: bool = True) -> list[Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    store = Store(out_dir)
    fetcher = Fetcher()
    url_to_path: dict[str, Path] = {}
    html_pages: list[tuple[str, Path]] = []
    saved: list[Path] = []
    try:
        for raw in urls:
            url = normalize_url(raw)
            result = fetcher.fetch(url)
            if result.status >= 400:
                continue
            key = normalize_url(result.final_url)
            dest = store.write(key, result.body, result.content_type)
            url_to_path[key] = dest
            saved.append(dest)
            if "html" in result.content_type.lower():
                html_pages.append((key, dest))
                if include_assets:
                    for found in extract(result.body, result.content_type, result.final_url):
                        if found.kind == "html":
                            continue
                        if found.url in url_to_path:
                            continue
                        try:
                            asset = fetcher.fetch(found.url)
                        except Exception:
                            continue
                        if asset.status >= 400:
                            continue
                        asset_key = normalize_url(asset.final_url)
                        asset_path = store.write(asset_key, asset.body, asset.content_type)
                        url_to_path[asset_key] = asset_path
                        saved.append(asset_path)
        for page_url, path in html_pages:
            rewrite(path, page_url, url_to_path)
    finally:
        fetcher.close()
    return saved
