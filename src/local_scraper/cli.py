from __future__ import annotations

import argparse
import sys


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="local-scraper",
        description="Scan a website, pick subpages, and save a local copy.",
    )
    parser.add_argument("--web", action="store_true", help="Open the browser UI instead of the desktop window")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--no-browser", action="store_true")
    args = parser.parse_args(argv)
    if args.web:
        from local_scraper.app import run_app

        run_app(host=args.host, port=args.port, open_browser=not args.no_browser)
    else:
        from local_scraper.gui import run_gui

        run_gui()
    return 0


if __name__ == "__main__":
    sys.exit(main())
