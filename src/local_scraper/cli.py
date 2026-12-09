from __future__ import annotations

import argparse
import sys

from local_scraper.app import run_app


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="local-scraper",
        description="Scan a website, pick subpages, and save a local copy.",
    )
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--no-browser", action="store_true")
    args = parser.parse_args(argv)
    run_app(host=args.host, port=args.port, open_browser=not args.no_browser)
    return 0


if __name__ == "__main__":
    sys.exit(main())
