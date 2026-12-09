"""Optional static preview of a finished mirror."""

from __future__ import annotations

from pathlib import Path


def serve(out_dir: Path, host: str = "127.0.0.1", port: int = 8000) -> None:
    raise NotImplementedError("local preview server not implemented yet")
