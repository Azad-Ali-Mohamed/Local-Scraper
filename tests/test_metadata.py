from __future__ import annotations

import json

from local_scraper.metadata import (
    DOWNLOAD_FOR_CHOICES,
    FILENAME,
    LICENSE_CHOICES,
    build_metadata,
    license_url_for,
    load_metadata,
    write_metadata,
)


def test_build_metadata_defaults():
    data = build_metadata(source="https://example.com/", original_documentation="")
    assert data["source"] == "https://example.com/"
    assert data["original_documentation"] == "https://example.com/"
    assert data["license"] == "Unknown / not stated"
    assert data["license_url"] == ""
    assert data["downloaded_for"] == DOWNLOAD_FOR_CHOICES[0] == "personal use"
    assert data["modified"] is False
    assert data["modification"] == ""
    assert data["pages"] == 0
    assert data["generated_at"]


def test_build_metadata_license_url_default():
    data = build_metadata(
        source="https://example.com/",
        original_documentation="Docs",
        license_name="MIT",
        pages=12,
    )
    assert data["license"] == "MIT"
    assert data["license_url"] == license_url_for("MIT")
    assert data["pages"] == 12


def test_build_metadata_rejects_unknown_license_label():
    data = build_metadata(
        source="https://example.com/",
        original_documentation="Docs",
        license_name="Not a real license",
        license_url="https://example.com/license",
    )
    assert data["license"] == "Unknown / not stated"
    assert data["license_url"] == ""


def test_write_and_load_metadata(tmp_path):
    meta = build_metadata(
        source="https://example.com/",
        original_documentation="Docs",
        license_name="Apache-2.0",
        downloaded_for="education or research",
        modified=True,
        modification="rebuilt the stylesheet",
        pages=3,
    )
    path = write_metadata(tmp_path, meta)
    assert path.name == FILENAME
    assert path.is_file()
    data = json.loads(path.read_text(encoding="utf-8"))
    assert data["license"] == "Apache-2.0"
    assert data["downloaded_for"] == "education or research"
    assert data["modified"] is True
    assert data["modification"] == "rebuilt the stylesheet"
    assert data["pages"] == 3
    assert load_metadata(tmp_path) == data


def test_license_choices_are_standard():
    labels = [label for label, _ in LICENSE_CHOICES]
    assert "Unknown / not stated" in labels
    assert "MIT" in labels
    assert "Other" in labels
    assert "personal use" in DOWNLOAD_FOR_CHOICES
