from __future__ import annotations

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import httpx
import pytest

from local_scraper.app import make_handler


PAGES = {
    "/": b'<html><head><title>Home</title></head><body><a href="/about">About</a></body></html>',
    "/about": b"<html><head><title>About</title></head><body>about</body></html>",
}


@pytest.fixture()
def site():
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            body = PAGES.get(self.path)
            if body is None:
                self.send_response(404)
                self.end_headers()
                return
            self.send_response(200)
            self.send_header("Content-Type", "text/html")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, format, *args):
            return

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    host, port = server.server_address[:2]
    yield f"http://{host}:{port}"
    server.shutdown()
    server.server_close()


@pytest.fixture()
def app_url():
    handler = make_handler()
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    host, port = server.server_address[:2]
    yield f"http://{host}:{port}"
    server.shutdown()
    server.server_close()


def test_index_is_an_application_page(app_url):
    r = httpx.get(app_url + "/")
    assert r.status_code == 200
    assert "Local Scraper" in r.text
    assert "Scan" in r.text


def test_discover_api_lists_subpages(site, app_url):
    r = httpx.post(
        app_url + "/api/discover",
        json={"url": site + "/", "max_depth": 1},
        timeout=20,
    )
    assert r.status_code == 200
    pages = r.json()["pages"]
    paths = {p["path"] for p in pages}
    assert "/" in paths
    assert "/about" in paths
