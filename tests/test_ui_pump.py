from __future__ import annotations

import threading
import time

import pytest

tk = pytest.importorskip("tkinter")


def test_ui_pump_delivers_events_posted_from_a_worker():
    from local_scraper.ui_pump import UiPump

    root = tk.Tk()
    root.withdraw()
    got: list[str] = []
    try:
        pump = UiPump(root, lambda ev: got.append(ev))

        def work() -> None:
            pump.post("page-one")

        threading.Thread(target=work, daemon=True).start()
        deadline = time.time() + 2
        while time.time() < deadline and not got:
            root.update()
            time.sleep(0.02)
        assert got == ["page-one"]
    finally:
        root.destroy()
