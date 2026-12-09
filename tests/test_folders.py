from pathlib import Path

from local_scraper.folders import choose_directory


def test_choose_directory_returns_path_from_picker():
    path = choose_directory(ask=lambda initial=None: "/tmp/site-copies")
    assert path == Path("/tmp/site-copies")


def test_choose_directory_cancel_returns_none():
    assert choose_directory(ask=lambda initial=None: "") is None
