from pathlib import Path

import pytest

tk = pytest.importorskip("tkinter")


def test_browse_sets_save_folder(monkeypatch):
    from local_scraper.gui import LocalScraperApp

    monkeypatch.setattr(
        "local_scraper.gui.choose_directory",
        lambda initial=None: Path("/tmp/picked-copies"),
    )
    root = tk.Tk()
    root.withdraw()
    try:
        app = LocalScraperApp(root)
        app.on_browse()
        assert app.out_var.get() == "/tmp/picked-copies"
    finally:
        root.destroy()
