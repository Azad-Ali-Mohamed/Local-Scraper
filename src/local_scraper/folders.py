"""Native folder picker for the save-copy path."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path


def choose_directory(*, initial: Path | str | None = None, ask=None) -> Path | None:
    start = str(initial) if initial else None
    if ask is None:
        ask = _native_ask
    raw = ask(initial=start)
    if not raw:
        return None
    return Path(raw).expanduser()


def _native_ask(*, initial: str | None = None) -> str:
    zenity = shutil.which("zenity")
    if zenity:
        cmd = [
            zenity,
            "--file-selection",
            "--directory",
            "--title=Save copy to",
        ]
        if initial:
            cmd.append(f"--filename={initial.rstrip('/')}/")
        proc = subprocess.run(cmd, check=False, capture_output=True, text=True)
        if proc.returncode != 0:
            return ""
        return proc.stdout.strip()
    from tkinter import filedialog

    return filedialog.askdirectory(title="Save copy to", initialdir=initial or "") or ""
