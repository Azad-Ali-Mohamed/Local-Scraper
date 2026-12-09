"""Copy selected pages (and optional assets) into a local folder."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

from local_scraper.extract import extract
from local_scraper.fetcher import Fetcher
from local_scraper.frontier import normalize_url
from local_scraper.metadata import write_metadata
from local_scraper.rewrite import rewrite
from local_scraper.store import Store


@dataclass
class CopyReport:
    files: list[Path] = field(default_factory=list)
    bytes: int = 0


def copy_pages(
    urls: list[str],
    out_dir: Path,
    include_assets: bool = True,
    *,
    metadata: dict | None = None,
    on_progress: Callable[[int, int], None] | None = None,
) -> CopyReport:
    out_dir.mkdir(parents=True, exist_ok=True)
    store = Store(out_dir)
    fetcher = Fetcher()
    url_to_path: dict[str, Path] = {}
    html_pages: list[tuple[str, Path]] = []
    report = CopyReport()
    html_count = 0
    try:
        for raw in urls:
            url = normalize_url(raw)
            result = fetcher.fetch(url)
            if result.status >= 400:
                continue
            key = normalize_url(result.final_url)
            dest = store.write(key, result.body, result.content_type)
            url_to_path[key] = dest
            report.files.append(dest)
            report.bytes += dest.stat().st_size
            if on_progress is not None:
                on_progress(len(report.files), report.bytes)
            if "html" in result.content_type.lower():
                html_count += 1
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
                        report.files.append(asset_path)
                        report.bytes += asset_path.stat().st_size
                        if on_progress is not None:
                            on_progress(len(report.files), report.bytes)
        for page_url, path in html_pages:
            rewrite(path, page_url, url_to_path)
        if metadata is None:
            metadata = {
                "source": urls[0] if urls else "",
                "original_documentation": urls[0] if urls else "",
                "license": "Unknown / not stated",
                "license_url": "",
                "downloaded_for": "personal use",
                "modified": False,
                "modification": "",
                "pages": len(urls),
                "generated_by": "Local Scrape",
            }
        metadata = dict(metadata)
        metadata["pages"] = html_count
        write_metadata(out_dir, metadata)
    finally:
        fetcher.close()
    return report
