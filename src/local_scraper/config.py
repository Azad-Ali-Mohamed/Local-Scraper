from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlparse


@dataclass(frozen=True)
class CrawlConfig:
    start_url: str
    out_dir: Path
    max_depth: int = 3
    max_pages: int = 500
    max_bytes: int = 200 * 1024 * 1024
    same_host: bool = True
    include_assets_cross_origin: bool = True
    include_js: bool = False
    concurrency: int = 4
    delay_s: float = 0.5
    timeout_s: float = 20.0
    user_agent: str = "LocalScraper/0.1 (+https://github.com/Azad-Ali-Mohamed/Local-Scraper)"
    respect_robots: bool = True

    def host(self) -> str:
        return urlparse(self.start_url).hostname or ""
