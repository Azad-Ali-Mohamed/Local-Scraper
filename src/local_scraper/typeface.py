"""Register bundled OpenDyslexic so Tk can use it."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

FONT_DIR = Path(__file__).parent / "fonts"
FAMILY = "OpenDyslexic"
FAMILY_MONO = "OpenDyslexicMono"


def install_fonts() -> tuple[str, str]:
    dest = Path.home() / ".local/share/fonts/local-scraper"
    dest.mkdir(parents=True, exist_ok=True)
    if FONT_DIR.is_dir():
        for src in FONT_DIR.glob("*.otf"):
            target = dest / src.name
            if not target.exists() or target.stat().st_size != src.stat().st_size:
                shutil.copy2(src, target)
    fc = shutil.which("fc-cache")
    if fc:
        subprocess.run([fc, "-f", str(dest)], check=False, capture_output=True)
    return FAMILY, FAMILY_MONO
