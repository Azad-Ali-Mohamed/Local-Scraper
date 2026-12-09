"""One crawl job. Full loop lands after the module seams are in place."""

from __future__ import annotations

from local_scraper.config import CrawlConfig
from local_scraper.frontier import Frontier
from local_scraper.store import Store


class Job:
    def __init__(self, config: CrawlConfig) -> None:
        self.config = config
        self.frontier = Frontier()
        self.store = Store(config.out_dir)

    def run(self) -> None:
        self.config.out_dir.mkdir(parents=True, exist_ok=True)
        self.frontier.seed(self.config.start_url)
        raise NotImplementedError(
            "Crawl loop not implemented yet. See ARCHITECTURE.md for the pipeline."
        )
