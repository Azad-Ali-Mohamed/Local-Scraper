from pathlib import Path

import pytest

from local_scraper.discover import DiscoveredPage
from local_scraper.metadata import license_url_for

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


def test_status_terminal_records_log_lines(monkeypatch):
    from local_scraper.gui import LocalScraperApp

    monkeypatch.setattr(
        "local_scraper.gui.choose_directory",
        lambda initial=None: Path("/tmp/picked-copies"),
    )
    root = tk.Tk()
    root.withdraw()
    try:
        app = LocalScraperApp(root)
        app.log("scan started")
        app.log("scan stopped")
        text = app.terminal_text()
        assert "scan started" in text
        assert "scan stopped" in text
    finally:
        root.destroy()


def test_build_metadata_from_form(monkeypatch):
    from local_scraper.gui import LocalScraperApp

    monkeypatch.setattr(
        "local_scraper.gui.choose_directory",
        lambda initial=None: Path("/tmp/picked-copies"),
    )
    root = tk.Tk()
    root.withdraw()
    try:
        app = LocalScraperApp(root)
        app.url_var.set("https://docs.ros.org/en/humble/index.html")
        app.orig_doc_var.set("ROS 2 Documentation")
        app.download_for_var.set("education or research")
        app.license_var.set("CC BY 4.0")
        app.license_url_var.set(license_url_for("CC BY 4.0"))
        app.modified_var.set(True)
        app.modification_var.set("rebuilt the stylesheet")
        meta = app._build_metadata(pages=2)
        assert meta["source"] == "https://docs.ros.org/en/humble/index.html"
        assert meta["original_documentation"] == "ROS 2 Documentation"
        assert meta["downloaded_for"] == "education or research"
        assert meta["license"] == "CC BY 4.0"
        assert meta["modified"] is True
        assert meta["modification"] == "rebuilt the stylesheet"
        assert meta["pages"] == 2
    finally:
        root.destroy()


def test_scan_layout_resizes_without_left_overlap():
    from local_scraper.gui import LocalScraperApp

    root = tk.Tk()
    root.withdraw()
    try:
        app = LocalScraperApp(root)
        app.on_new_scan()
        for i in range(20):
            app._append_page(
                DiscoveredPage(
                    url=f"https://example.com/page{i}",
                    path=f"/page{i}.html",
                    depth=i % 3,
                    title=f"Page number {i}",
                    parent=None,
                )
            )
        for width, height in ((720, 500), (880, 560), (1080, 720), (1400, 900)):
            root.geometry(f"{width}x{height}")
            root.update_idletasks()
            side_wrap = root.nametowidget(app._paned.panes()[0])
            main = root.nametowidget(app._paned.panes()[1])
            assert main.winfo_x() >= side_wrap.winfo_x() + side_wrap.winfo_width()
            for child in app._list.winfo_children():
                if child.winfo_manager() == "pack":
                    assert child.winfo_rootx() >= main.winfo_rootx()
        root.geometry("700x450")
        root.update_idletasks()
        assert (root.winfo_width(), root.winfo_height()) == (720, 500)
    finally:
        root.destroy()
