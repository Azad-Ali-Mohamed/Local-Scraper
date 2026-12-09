"""Metadata written into every scraped copy directory."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

FILENAME = "LOCAL-SCRAPE-METADATA.json"

DOWNLOAD_FOR_CHOICES: tuple[str, ...] = (
    "personal use",
    "education or research",
    "internal business use",
    "commercial use",
    "public sharing",
    "other",
)

LICENSE_CHOICES: tuple[tuple[str, str], ...] = (
    ("Unknown / not stated", ""),
    ("MIT", "https://opensource.org/licenses/MIT"),
    ("Apache-2.0", "https://www.apache.org/licenses/LICENSE-2.0"),
    ("BSD-2-Clause", "https://opensource.org/licenses/BSD-2-Clause"),
    ("BSD-3-Clause", "https://opensource.org/licenses/BSD-3-Clause"),
    ("CC BY 4.0", "https://creativecommons.org/licenses/by/4.0/"),
    ("CC BY-SA 4.0", "https://creativecommons.org/licenses/by-sa/4.0/"),
    ("CC0 1.0", "https://creativecommons.org/publicdomain/zero/1.0/"),
    ("GPL-2.0", "https://www.gnu.org/licenses/gpl-2.0.html"),
    ("GPL-3.0", "https://www.gnu.org/licenses/gpl-3.0.html"),
    ("AGPL-3.0", "https://www.gnu.org/licenses/agpl-3.0.html"),
    ("Other", ""),
)

LICENSE_URLS = dict(LICENSE_CHOICES)
UNKNOWN_LICENSE = "Unknown / not stated"


def license_url_for(license_name: str) -> str:
    return LICENSE_URLS.get(license_name, "")


def build_metadata(
    *,
    source: str,
    original_documentation: str,
    license_name: str = UNKNOWN_LICENSE,
    license_url: str = "",
    downloaded_for: str = DOWNLOAD_FOR_CHOICES[0],
    modified: bool = False,
    modification: str = "",
    pages: int = 0,
    generated_by: str = "Local Scrape",
) -> dict:
    """Return the metadata dict for a scrape.

    Standard choices are for downloaded_for; license_name must be one of
    LICENSE_CHOICES. An unknown license gets a blank URL so the metadata file
    never claims a license the user did not choose.
    """
    if license_name not in LICENSE_URLS:
        license_name = UNKNOWN_LICENSE
        license_url = ""
    elif not license_url.strip():
        license_url = license_url_for(license_name)
    original_documentation = original_documentation.strip() or source.strip()
    return {
        "source": source.strip(),
        "original_documentation": original_documentation,
        "license": license_name,
        "license_url": license_url.strip(),
        "downloaded_for": downloaded_for,
        "modified": bool(modified),
        "modification": modification.strip(),
        "pages": int(pages),
        "generated_by": generated_by,
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }


def write_metadata(copy_dir: Path, metadata: dict) -> Path:
    copy_dir.mkdir(parents=True, exist_ok=True)
    dest = copy_dir / FILENAME
    payload = dict(metadata)
    payload.setdefault("generated_at", datetime.now(timezone.utc).isoformat(timespec="seconds"))
    dest.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return dest


def load_metadata(copy_dir: Path) -> dict:
    path = Path(copy_dir) / FILENAME
    if not path.exists():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}
    return data if isinstance(data, dict) else {}
