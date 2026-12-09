from __future__ import annotations

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

from local_scraper.copy_job import copy_pages
from local_scraper.metadata import FILENAME, build_metadata, license_url_for


PAGES = {
    "/": (
        b"<html><head><title>Home</title></head><body>"
        b'<a href="/about">About</a>'
        b'<img src="/logo.png">'
        b"</body></html>"
    ),
    "/about": b"<html><head><title>About</title></head><body>about</body></html>",
    "/logo.png": b"\x89PNG\r\n",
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


def _html_files(out: Path) -> list[Path]:
    return list(out.rglob("*.html"))


def test_copy_selected_pages_skips_assets_when_disabled(site, tmp_path):
    copy_pages([site + "/", site + "/about"], tmp_path, include_assets=False)
    assert len(_html_files(tmp_path)) == 2
    assert list(tmp_path.rglob("*.png")) == []


def test_copy_with_assets_saves_images(site, tmp_path):
    copy_pages([site + "/"], tmp_path, include_assets=True)
    pngs = list(tmp_path.rglob("*.png"))
    assert pngs, "expected mirrored logo.png"
    assert _html_files(tmp_path)


def test_copy_rewrites_links_to_local_paths(site, tmp_path):
    copy_pages([site + "/", site + "/about"], tmp_path, include_assets=False)
    home = min(_html_files(tmp_path), key=lambda p: len(p.parts))
    text = home.read_text(encoding="utf-8")
    assert "about" in text
    assert site not in text


def test_copy_reports_total_bytes(site, tmp_path):
    report = copy_pages([site + "/"], tmp_path, include_assets=True)
    assert report.files
    assert report.bytes == sum(p.stat().st_size for p in report.files)
    assert report.bytes > 0


def test_copy_writes_metadata_file(site, tmp_path):
    meta = build_metadata(
        source=site + "/",
        original_documentation="Test docs",
        license_name="MIT",
        pages=1,
    )
    copy_pages([site + "/"], tmp_path, include_assets=False, metadata=meta)
    data = json.loads((tmp_path / FILENAME).read_text(encoding="utf-8"))
    assert data["source"] == site + "/"
    assert data["original_documentation"] == "Test docs"
    assert data["license"] == "MIT"
    assert data["license_url"] == license_url_for("MIT")
    assert data["downloaded_for"] == "personal use"
    assert data["pages"] == 1


def test_copy_writes_default_metadata_when_none(site, tmp_path):
    copy_pages([site + "/"], tmp_path, include_assets=False)
    data = json.loads((tmp_path / FILENAME).read_text(encoding="utf-8"))
    assert data["license"] == "Unknown / not stated"
    assert data["license_url"] == ""
    assert data["downloaded_for"] == "personal use"
    assert data["pages"] == 1
