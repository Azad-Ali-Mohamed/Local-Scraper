from __future__ import annotations

import json
from pathlib import Path

from local_scraper.library import Artifact, delete_artifact, load_artifacts, save_artifact


def test_save_and_load_artifact(tmp_path):
    art = Artifact(
        id="abc",
        start_url="https://docs.ros.org/en/humble/index.html",
        scan_depth=1,
        pages=[{"url": "https://docs.ros.org/en/humble/index.html", "path": "/", "depth": 0, "title": "Home", "parent": None}],
        copy_dir=str(tmp_path / "docs.ros.org"),
        bytes=1234,
    )
    save_artifact(art, root=tmp_path)
    loaded = load_artifacts(root=tmp_path)
    assert len(loaded) == 1
    assert loaded[0].start_url == art.start_url
    assert loaded[0].scan_depth == 1
    assert loaded[0].bytes == 1234


def test_delete_artifact_removes_record_and_copy(tmp_path):
    copy = tmp_path / "site"
    copy.mkdir()
    (copy / "index.html").write_text("x")
    art = Artifact(id="gone", start_url="http://example.com/", scan_depth=0, pages=[], copy_dir=str(copy), bytes=1)
    save_artifact(art, root=tmp_path)
    delete_artifact(art, root=tmp_path)
    assert load_artifacts(root=tmp_path) == []
    assert not copy.exists()
