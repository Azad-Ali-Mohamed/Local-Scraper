"""Map URLs onto files under out_dir."""

from __future__ import annotations

from pathlib import Path
from urllib.parse import urlparse


class Store:
    def __init__(self, out_dir: Path) -> None:
        self.out_dir = out_dir.resolve()

    def path_for(self, url: str, content_type: str = "") -> Path:
        parsed = urlparse(url)
        host = parsed.netloc or parsed.hostname or "unknown"
        path = parsed.path or "/"
        ctype = (content_type or "").lower()
        is_html = "html" in ctype
        suffix = Path(path).suffix
        if path.endswith("/") or (is_html and not suffix):
            rel = Path(host) / path.lstrip("/") / "index.html"
        else:
            rel = Path(host) / path.lstrip("/")
        target = (self.out_dir / rel).resolve()
        if not str(target).startswith(str(self.out_dir)):
            raise ValueError(f"refusing path escape: {url}")
        return target

    def write(self, url: str, body: bytes, content_type: str = "") -> Path:
        dest = self.path_for(url, content_type)
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(body)
        return dest
