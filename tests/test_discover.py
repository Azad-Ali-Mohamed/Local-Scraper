from __future__ import annotations

import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from local_scraper.discover import discover


PAGES = {
    "/": (
        b"<html><head><title>Home</title></head><body>"
        b'<a href="/about">About</a>'
        b'<a href="/blog">Blog</a>'
        b'<img src="/logo.png">'
        b"</body></html>"
    ),
    "/about": (
        b"<html><head><title>About</title></head><body>"
        b'<a href="/team">Team</a>'
        b"</body></html>"
    ),
    "/blog": b"<html><head><title>Blog</title></head><body>posts</body></html>",
    "/team": b"<html><head><title>Team</title></head><body>people</body></html>",
    "/logo.png": b"\x89PNG",
}


@pytest.fixture()
def site():
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            body = PAGES.get(self.path.split("?", 1)[0])
            if body is None:
                self.send_response(404)
                self.end_headers()
                return
            ctype = "image/png" if self.path.endswith(".png") else "text/html"
            self.send_response(200)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, format, *args):
            return

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    host, port = server.server_address[:2]
    yield f"http://{host}:{port}"
    server.shutdown()
    server.server_close()


def test_discover_lists_same_host_pages_up_to_depth(site):
    pages = discover(site + "/", max_depth=1)
    by_path = {p.path: p for p in pages}
    assert "/" in by_path
    assert "/about" in by_path
    assert "/blog" in by_path
    assert "/team" not in by_path
    assert "/logo.png" not in by_path
    assert by_path["/about"].depth == 1
    assert by_path["/about"].title == "About"


def test_discover_deeper_includes_nested_page(site):
    pages = discover(site + "/", max_depth=2)
    paths = {p.path for p in pages}
    assert "/team" in paths
    assert all(p.kind == "html" for p in pages)


def test_discover_stop_keeps_pages_found_so_far(site):
    cancel = threading.Event()
    seen: list[str] = []

    def on_page(page):
        seen.append(page.path)
        if page.path == "/":
            cancel.set()

    pages = discover(site + "/", max_depth=2, cancel=cancel, on_page=on_page)
    paths = {p.path for p in pages}
    assert "/" in paths
    assert paths == set(seen)
    assert "/team" not in paths


def test_discover_can_continue_deeper_from_known_pages(site):
    first = discover(site + "/", max_depth=0)
    assert {p.path for p in first} == {"/"}
    second = discover(site + "/", max_depth=2, known=first)
    paths = {p.path for p in second}
    assert "/" in paths
    assert "/about" in paths
    assert "/team" in paths
