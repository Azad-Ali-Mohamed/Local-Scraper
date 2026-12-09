"""Local web application for scanning a site and copying selected pages."""

from __future__ import annotations

import json
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

from local_scraper.copy_job import copy_pages
from local_scraper.discover import discover
from local_scraper.metadata import build_metadata

INDEX = Path(__file__).parent / "web" / "index.html"
DEFAULT_OUT = Path.home() / "Local-Scraper-copies"


def _json_response(handler: BaseHTTPRequestHandler, status: int, payload: dict) -> None:
    body = json.dumps(payload).encode("utf-8")
    handler.send_response(status)
    handler.send_header("Content-Type", "application/json")
    handler.send_header("Content-Length", str(len(body)))
    handler.end_headers()
    handler.wfile.write(body)


def _read_json(handler: BaseHTTPRequestHandler) -> dict:
    length = int(handler.headers.get("Content-Length") or 0)
    raw = handler.rfile.read(length) if length else b"{}"
    data = json.loads(raw.decode("utf-8") or "{}")
    if not isinstance(data, dict):
        raise ValueError("expected a JSON object")
    return data


def make_handler():
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path.split("?", 1)[0] not in ("/", "/index.html"):
                self.send_error(404)
                return
            body = INDEX.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_POST(self):
            path = self.path.split("?", 1)[0]
            try:
                data = _read_json(self)
            except Exception as exc:
                _json_response(self, 400, {"error": str(exc)})
                return
            if path == "/api/discover":
                self._discover(data)
            elif path == "/api/copy":
                self._copy(data)
            else:
                self.send_error(404)

        def _discover(self, data: dict) -> None:
            url = str(data.get("url") or "").strip()
            if not url.startswith(("http://", "https://")):
                _json_response(self, 400, {"error": "URL must start with http:// or https://"})
                return
            try:
                max_depth = int(data.get("max_depth", 1))
            except (TypeError, ValueError):
                max_depth = 1
            max_depth = max(0, min(max_depth, 4))
            try:
                pages = discover(url, max_depth=max_depth)
            except Exception as exc:
                _json_response(self, 400, {"error": str(exc)})
                return
            _json_response(
                self,
                200,
                {
                    "pages": [
                        {
                            "url": p.url,
                            "path": p.path,
                            "depth": p.depth,
                            "title": p.title,
                            "parent": p.parent,
                        }
                        for p in pages
                    ],
                    "out_dir": str(DEFAULT_OUT),
                },
            )

        def _copy(self, data: dict) -> None:
            urls = data.get("urls") or []
            if not isinstance(urls, list) or not urls:
                _json_response(self, 400, {"error": "Select at least one page"})
                return
            include_assets = bool(data.get("include_assets", True))
            out = Path(str(data.get("out_dir") or DEFAULT_OUT)).expanduser()
            if not out.is_absolute():
                out = (Path.cwd() / out).resolve()
            host = urlparse(str(urls[0])).hostname or "site"
            dest = out / host
            metadata = data.get("metadata")
            if not isinstance(metadata, dict):
                metadata = build_metadata(
                    source=str(urls[0]),
                    original_documentation=str(urls[0]),
                )
            metadata = dict(metadata)
            metadata.setdefault("pages", len(urls))
            try:
                saved = copy_pages(
                    [str(u) for u in urls],
                    dest,
                    include_assets=include_assets,
                    metadata=metadata,
                )
            except Exception as exc:
                _json_response(self, 400, {"error": str(exc)})
                return
            _json_response(self, 200, {"files": len(saved), "out_dir": str(dest), "metadata": metadata})

        def log_message(self, format, *args):
            return

    return Handler


def run_app(host: str = "127.0.0.1", port: int = 8765, open_browser: bool = True) -> None:
    server = ThreadingHTTPServer((host, port), make_handler())
    url = f"http://{host}:{port}/"
    print(f"Local Scraper running at {url}")
    if open_browser:
        threading.Timer(0.4, lambda: webbrowser.open(url)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")
    finally:
        server.server_close()
