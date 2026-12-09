from __future__ import annotations

import argparse
import sys
from pathlib import Path

from local_scraper.config import CrawlConfig
from local_scraper.job import Job


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="local-scraper",
        description="Download a website into a browsable local copy.",
    )
    parser.add_argument("url", nargs="?", help="Start URL")
    parser.add_argument("--out", type=Path, default=Path("mirror"), help="Output directory")
    parser.add_argument("--max-depth", type=int, default=3)
    parser.add_argument("--max-pages", type=int, default=500)
    args = parser.parse_args(argv)

    if not args.url:
        parser.print_help()
        print("\nArchitecture: see ARCHITECTURE.md")
        return 0

    config = CrawlConfig(
        start_url=args.url,
        out_dir=args.out,
        max_depth=args.max_depth,
        max_pages=args.max_pages,
    )
    Job(config).run()
    return 0


if __name__ == "__main__":
    sys.exit(main())
