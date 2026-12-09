"""Saved scans / local copies."""

from __future__ import annotations

import json
import shutil
import uuid
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path

DEFAULT_ROOT = Path.home() / "Local-Scraper-copies"


@dataclass
class Artifact:
    id: str
    start_url: str
    scan_depth: int
    pages: list[dict]
    copy_dir: str | None = None
    bytes: int = 0
    meta: dict = field(default_factory=dict)
    updated_at: str = ""

    def __post_init__(self) -> None:
        if not self.id:
            self.id = uuid.uuid4().hex[:12]
        if not self.updated_at:
            self.updated_at = datetime.now(timezone.utc).isoformat(timespec="seconds")


def _jobs_dir(root: Path) -> Path:
    path = root / "jobs"
    path.mkdir(parents=True, exist_ok=True)
    return path


def save_artifact(art: Artifact, *, root: Path = DEFAULT_ROOT) -> Path:
    art.updated_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
    dest = _jobs_dir(root) / f"{art.id}.json"
    dest.write_text(json.dumps(asdict(art), indent=2), encoding="utf-8")
    return dest


def load_artifacts(*, root: Path = DEFAULT_ROOT) -> list[Artifact]:
    jobs = _jobs_dir(root)
    items: list[Artifact] = []
    for path in sorted(jobs.glob("*.json"), key=lambda p: p.stat().st_mtime, reverse=True):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            items.append(Artifact(**data))
        except Exception:
            continue
    return items


def delete_artifact(art: Artifact, *, root: Path = DEFAULT_ROOT) -> None:
    record = _jobs_dir(root) / f"{art.id}.json"
    if record.exists():
        record.unlink()
    if art.copy_dir:
        copy = Path(art.copy_dir)
        if copy.is_dir():
            shutil.rmtree(copy, ignore_errors=True)
