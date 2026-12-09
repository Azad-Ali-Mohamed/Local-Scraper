"""Desktop window for scanning a site and copying selected pages."""

from __future__ import annotations

import os
import subprocess
import threading
import uuid
import webbrowser
from pathlib import Path
from tkinter import messagebox, ttk
import tkinter as tk
from urllib.parse import urlparse

from local_scraper.copy_job import copy_pages
from local_scraper.discover import DiscoveredPage, discover
from local_scraper.folders import choose_directory
from local_scraper.library import Artifact, delete_artifact, load_artifacts, save_artifact
from local_scraper.metadata import (
    DOWNLOAD_FOR_CHOICES,
    FILENAME,
    LICENSE_CHOICES,
    build_metadata,
    license_url_for,
)
from local_scraper.sizes import format_bytes
from local_scraper.typeface import FAMILY, FAMILY_MONO, install_fonts
from local_scraper.ui_pump import UiPump

APP_NAME = "Local Scrape"
ICON = Path(__file__).parent / "icons" / "local-scraper.png"
BG = "#ffffff"
INK = "#17171a"
MUTED = "#5c6370"
ACCENT = "#0053fd"
ACCENT_HOVER = "#0046d6"
LINE = "#e6eaf2"
DEFAULT_OUT = Path.home() / "Local-Scraper-copies"


def _style(root: tk.Tk, family: str = FAMILY, mono: str = FAMILY_MONO) -> None:
    root.configure(bg=BG)
    style = ttk.Style(root)
    try:
        style.theme_use("clam")
    except tk.TclError:
        pass
    font = (family, 11, "bold")
    title = (family, 22, "bold")
    small = (family, 10, "bold")
    heading = (family, 11, "bold")
    root.option_add("*Font", font)
    style.configure(".", background=BG, foreground=INK, font=font)
    style.configure("TFrame", background=BG)
    style.configure("TLabel", background=BG, foreground=INK, font=font)
    style.configure("Muted.TLabel", background=BG, foreground=MUTED, font=small)
    style.configure("Title.TLabel", background=BG, foreground=INK, font=title)
    style.configure("Heading.TLabel", background=BG, foreground=INK, font=heading)
    style.configure("TCheckbutton", background=BG, foreground=INK, font=font)
    style.configure("TCombobox", fieldbackground=BG, background=BG, foreground=INK, font=font)
    style.configure("TEntry", fieldbackground=BG, foreground=INK, font=font)
    style.configure(
        "Accent.TButton",
        background=ACCENT,
        foreground="#ffffff",
        font=(family, 11, "bold"),
        padding=(14, 10),
        borderwidth=0,
    )
    style.map("Accent.TButton", background=[("active", ACCENT_HOVER), ("disabled", "#99b6fe")])
    style.configure(
        "Ghost.TButton",
        background=BG,
        foreground=INK,
        font=font,
        padding=(12, 8),
        borderwidth=1,
        relief="solid",
    )
    style.map("Ghost.TButton", background=[("active", "#f4f7ff")])
    style.configure("TSeparator", background=LINE)


def _page_to_dict(page: DiscoveredPage) -> dict:
    return {
        "url": page.url,
        "path": page.path,
        "depth": page.depth,
        "title": page.title,
        "parent": page.parent,
        "kind": page.kind,
    }


def _page_from_dict(data: dict) -> DiscoveredPage:
    return DiscoveredPage(
        url=data["url"],
        path=data.get("path") or "/",
        depth=int(data.get("depth") or 0),
        title=data.get("title") or "",
        parent=data.get("parent"),
        kind=data.get("kind") or "html",
    )


def _open_path(path: Path) -> None:
    if os.name == "nt":
        os.startfile(path)  # type: ignore[attr-defined]
        return
    opener = "open" if os.uname().sysname == "Darwin" else "xdg-open"
    subprocess.Popen([opener, str(path)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def _home_file(copy_dir: Path) -> Path | None:
    for name in ("index.html", "index.htm"):
        direct = copy_dir / name
        if direct.exists():
            return direct
    matches = list(copy_dir.rglob("index.html"))
    return min(matches, key=lambda p: len(p.parts)) if matches else None


class LocalScraperApp:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title(APP_NAME)
        screen_w = root.winfo_screenwidth()
        screen_h = root.winfo_screenheight()
        width = min(1080, max(760, screen_w - 120))
        height = min(720, max(560, screen_h - 160))
        self.root.geometry(f"{width}x{height}")
        self.root.minsize(720, 500)
        self._set_icon()
        family, mono = FAMILY, FAMILY_MONO
        try:
            family, mono = install_fonts()
        except Exception:
            pass
        _style(root, family, mono)
        self._font = family
        self._mono = mono

        self.url_var = tk.StringVar()
        self.depth_var = tk.StringVar(value="1")
        self.out_var = tk.StringVar(value=str(DEFAULT_OUT))
        self.assets_var = tk.BooleanVar(value=True)
        self.orig_doc_var = tk.StringVar()
        self.download_for_var = tk.StringVar(value="personal use")
        self.license_var = tk.StringVar(value="Unknown / not stated")
        self.license_url_var = tk.StringVar()
        self.modified_var = tk.BooleanVar(value=False)
        self.modification_var = tk.StringVar()
        self.status_var = tk.StringVar(value="Choose New scan or open a saved copy.")
        self._pages: list[DiscoveredPage] = []
        self._checks: list[tk.BooleanVar] = []
        self._busy = False
        self._mode = ""
        self._cancel = threading.Event()
        self._header_built = False
        self._artifact: Artifact | None = None
        self._continuing = False

        self._build()
        self._pump = UiPump(self.root, self._on_ui_event)
        self.show_home()

    def _photo(self, name: str) -> tk.PhotoImage | None:
        path = ICON.with_name(name)
        if not path.exists():
            path = ICON
        if not path.exists():
            return None
        return tk.PhotoImage(file=str(path))

    def _set_icon(self) -> None:
        image = self._photo("local-scraper-128.png")
        if image is None:
            return
        self.root.iconphoto(True, image)
        self.root._icon_image = image

    def on_license_changed(self) -> None:
        self.license_url_var.set(license_url_for(self.license_var.get()))

    def _build_metadata(self, pages: int = 0) -> dict:
        return build_metadata(
            source=self.url_var.get().strip(),
            original_documentation=self.orig_doc_var.get().strip(),
            license_name=self.license_var.get(),
            license_url=self.license_url_var.get(),
            downloaded_for=self.download_for_var.get(),
            modified=bool(self.modified_var.get()),
            modification=self.modification_var.get(),
            pages=pages,
        )

    def _build(self) -> None:
        shell = ttk.Frame(self.root, padding=20)
        shell.pack(fill="both", expand=True)
        shell.columnconfigure(0, weight=1)
        shell.rowconfigure(0, weight=1)
        self._stage = ttk.Frame(shell)
        self._stage.grid(row=0, column=0, sticky="nsew")
        self._stage.columnconfigure(0, weight=1)
        self._stage.rowconfigure(0, weight=1)

        self._home = ttk.Frame(self._stage)
        self._library = ttk.Frame(self._stage)
        self._scan = ttk.Frame(self._stage)
        for frame in (self._home, self._library, self._scan):
            frame.grid(row=0, column=0, sticky="nsew")

        self._build_home()
        self._build_library()
        self._build_scan()

        term_wrap = tk.Frame(shell, bg=LINE, highlightthickness=0)
        term_wrap.grid(row=1, column=0, sticky="ew", pady=(14, 0))
        term_inner = tk.Frame(term_wrap, bg="#17171a")
        term_inner.pack(fill="both", expand=True, padx=1, pady=1)
        tk.Label(
            term_inner,
            text="Status",
            bg="#17171a",
            fg="#9aa3b2",
            font=(self._mono, 9, "bold"),
            anchor="w",
        ).pack(fill="x", padx=8, pady=(4, 0))
        self._term = tk.Text(
            term_inner,
            height=6,
            wrap="word",
            bg="#17171a",
            fg="#e8eaed",
            insertbackground="#e8eaed",
            relief="flat",
            borderwidth=0,
            highlightthickness=0,
            font=(self._mono, 10),
            state="disabled",
        )
        self._term.pack(fill="both", expand=True, padx=8, pady=(0, 8))
        self.log(f"{APP_NAME} ready.")

    def _build_home(self) -> None:
        box = ttk.Frame(self._home)
        box.place(relx=0.5, rely=0.42, anchor="center")
        icon = self._photo("local-scraper-128.png")
        if icon is not None:
            self._home_icon = icon
            tk.Label(box, image=icon, bg=BG).pack(pady=(0, 16))
        ttk.Label(box, text=APP_NAME, style="Title.TLabel").pack()
        ttk.Label(
            box,
            text="Scan a site, pick pages, save a local copy.",
            style="Muted.TLabel",
        ).pack(pady=(8, 28))
        ttk.Button(box, text="New scan", style="Accent.TButton", command=self.on_new_scan).pack(
            fill="x", pady=(0, 10)
        )
        ttk.Button(box, text="My copies", style="Ghost.TButton", command=self.show_library).pack(fill="x")

    def _build_library(self) -> None:
        top = ttk.Frame(self._library)
        top.pack(fill="x", pady=(0, 12))
        ttk.Button(top, text="Home", style="Ghost.TButton", command=self.show_home).pack(side="left")
        ttk.Label(top, text="My copies", style="Title.TLabel").pack(side="left", padx=16)
        self._lib_list = ttk.Frame(self._library)
        self._lib_list.pack(fill="both", expand=True)

    def _build_scan(self) -> None:
        self._scan.columnconfigure(0, weight=1)
        self._scan.rowconfigure(0, weight=1)
        paned = ttk.PanedWindow(self._scan, orient="horizontal")
        paned.grid(row=0, column=0, sticky="nsew")
        self._paned = paned
        side_wrap = ttk.Frame(paned, padding=(0, 0, 14, 0))
        paned.add(side_wrap, weight=0)
        side_canvas = tk.Canvas(side_wrap, bg=BG, highlightthickness=0, bd=0, width=340)
        side_scroll = ttk.Scrollbar(side_wrap, orient="vertical", command=side_canvas.yview)
        side_canvas.configure(yscrollcommand=side_scroll.set)
        side_canvas.pack(side="left", fill="y", expand=True)
        side_scroll.pack(side="right", fill="y")
        side = ttk.Frame(side_canvas)
        side_window = side_canvas.create_window((0, 0), window=side, anchor="nw")
        side.bind("<Configure>", lambda _e: side_canvas.configure(scrollregion=side_canvas.bbox("all")))
        side_canvas.bind("<Configure>", lambda e: side_canvas.itemconfigure(side_window, width=e.width))

        def _wheel(event):
            if event.delta:
                side_canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")
            return "break"

        side_canvas.bind("<MouseWheel>", _wheel)
        side.bind("<MouseWheel>", _wheel)

        ttk.Button(side, text="Home", style="Ghost.TButton", command=self.show_home).pack(anchor="w", pady=(0, 16))
        ttk.Label(side, text=APP_NAME, style="Heading.TLabel").pack(anchor="w")
        ttk.Label(
            side,
            text="Scan a site, pick pages, save a local copy.",
            style="Muted.TLabel",
            wraplength=340,
        ).pack(anchor="w", pady=(6, 24))

        ttk.Label(side, text="Start URL", style="Heading.TLabel").pack(anchor="w")
        ttk.Entry(side, textvariable=self.url_var, width=36).pack(fill="x", pady=(10, 22))

        ttk.Label(side, text="Scan depth", style="Heading.TLabel").pack(anchor="w")
        ttk.Combobox(
            side,
            textvariable=self.depth_var,
            values=("0", "1", "2", "3", "4"),
            state="readonly",
            width=8,
        ).pack(anchor="w", pady=(10, 6))
        ttk.Label(
            side,
            text="0 = this page only; 1 = plus links",
            style="Muted.TLabel",
        ).pack(anchor="w", pady=(0, 22))

        scan_row = ttk.Frame(side)
        scan_row.pack(fill="x", pady=(0, 22))
        self.scan_btn = ttk.Button(scan_row, text="Scan", style="Accent.TButton", command=self.on_scan)
        self.scan_btn.pack(side="left", fill="x", expand=True)
        self.cancel_btn = ttk.Button(
            scan_row, text="Stop", style="Ghost.TButton", command=self.on_cancel, state="disabled"
        )
        self.cancel_btn.pack(side="left", padx=(8, 0))

        ttk.Checkbutton(
            side,
            text="Get assets (CSS, images, fonts)",
            variable=self.assets_var,
        ).pack(anchor="w", pady=(0, 22))

        ttk.Label(side, text="Save copy to", style="Heading.TLabel").pack(anchor="w")
        path_row = ttk.Frame(side)
        path_row.pack(fill="x", pady=(10, 22))
        ttk.Entry(path_row, textvariable=self.out_var).pack(side="left", fill="x", expand=True)
        ttk.Button(path_row, text="Browse", style="Ghost.TButton", command=self.on_browse).pack(
            side="left", padx=(8, 0)
        )

        details = ttk.LabelFrame(side, text="Copy details", padding=12, width=340)
        details.pack(fill="x", pady=(0, 16))
        ttk.Label(details, text="Original documentation", style="Muted.TLabel").pack(anchor="w")
        ttk.Entry(details, textvariable=self.orig_doc_var).pack(fill="x", pady=(6, 12))
        ttk.Label(details, text="Downloaded for", style="Muted.TLabel").pack(anchor="w")
        ttk.Combobox(
            details,
            textvariable=self.download_for_var,
            values=list(DOWNLOAD_FOR_CHOICES),
            state="readonly",
        ).pack(fill="x", pady=(6, 12))
        ttk.Label(details, text="License", style="Muted.TLabel").pack(anchor="w")
        license_box = ttk.Combobox(
            details,
            textvariable=self.license_var,
            values=[label for label, _ in LICENSE_CHOICES],
            state="readonly",
        )
        license_box.pack(fill="x", pady=(6, 12))
        license_box.bind("<<ComboboxSelected>>", lambda _e: self.on_license_changed())
        ttk.Label(details, text="License URL", style="Muted.TLabel").pack(anchor="w")
        ttk.Entry(details, textvariable=self.license_url_var).pack(fill="x", pady=(6, 12))
        ttk.Checkbutton(details, text="This copy was modified", variable=self.modified_var).pack(anchor="w")
        ttk.Entry(details, textvariable=self.modification_var).pack(fill="x", pady=(6, 0))
        ttk.Label(
            details,
            text="Writes LOCAL-SCRAPE-METADATA.json here.",
            style="Muted.TLabel",
            wraplength=300,
        ).pack(anchor="w", pady=(10, 0))

        self.copy_btn = ttk.Button(
            side, text="Make local copy", style="Accent.TButton", command=self.on_copy, state="disabled"
        )
        self.copy_btn.pack(fill="x", pady=(4, 16))
        ttk.Label(side, textvariable=self.status_var, style="Muted.TLabel", wraplength=300).pack(anchor="w")

        main = ttk.Frame(paned)
        paned.add(main, weight=1)
        main.rowconfigure(2, weight=1)
        main.columnconfigure(0, weight=1)
        ttk.Label(
            main,
            text="Drag the divider between this list and the form to resize them.",
            style="Muted.TLabel",
            wraplength=420,
        ).grid(row=0, column=0, sticky="w", pady=(0, 6))
        head = ttk.Frame(main)
        head.grid(row=1, column=0, sticky="ew", pady=(0, 8))
        ttk.Label(head, text="Subpages", style="Heading.TLabel").pack(side="left")
        ttk.Button(head, text="Select all", style="Ghost.TButton", command=self.select_all).pack(side="right")
        ttk.Button(head, text="Select none", style="Ghost.TButton", command=self.select_none).pack(
            side="right", padx=(0, 8)
        )

        list_wrap = tk.Frame(main, bg=LINE, highlightthickness=0)
        list_wrap.grid(row=2, column=0, sticky="nsew")
        inner = tk.Frame(list_wrap, bg=BG)
        inner.pack(fill="both", expand=True, padx=1, pady=1)
        self._canvas = tk.Canvas(inner, bg=BG, highlightthickness=0, bd=0)
        scroll = ttk.Scrollbar(inner, orient="vertical", command=self._canvas.yview)
        xscroll = ttk.Scrollbar(inner, orient="horizontal", command=self._canvas.xview)
        self._list = tk.Frame(self._canvas, bg=BG)
        self._list.bind("<Configure>", lambda _e: self._canvas.configure(scrollregion=self._canvas.bbox("all")))
        self._list_window = self._canvas.create_window((0, 0), window=self._list, anchor="nw")
        self._canvas.configure(yscrollcommand=scroll.set, xscrollcommand=xscroll.set)
        self._canvas.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")
        xscroll.pack(side="bottom", fill="x")
        self._canvas.bind("<Configure>", self._on_canvas_size)
        self._placeholder()

    def _show(self, frame: ttk.Frame) -> None:
        frame.tkraise()

    def show_home(self) -> None:
        self._show(self._home)

    def show_library(self) -> None:
        self._refresh_library()
        self._show(self._library)

    def show_scan(self) -> None:
        self._show(self._scan)

    def on_new_scan(self) -> None:
        self._artifact = None
        self._continuing = False
        self._pages = []
        self._checks = []
        self.url_var.set("")
        self.orig_doc_var.set("")
        self.depth_var.set("1")
        self._placeholder()
        self.status_var.set("Paste a URL and press Scan.")
        self.show_scan()

    def _refresh_library(self) -> None:
        for child in self._lib_list.winfo_children():
            child.destroy()
        items = load_artifacts()
        if not items:
            ttk.Label(self._lib_list, text="No saved copies yet.", style="Muted.TLabel").pack(anchor="w", pady=20)
            return
        for art in items:
            row = tk.Frame(self._lib_list, bg=BG, highlightbackground=LINE, highlightthickness=1)
            row.pack(fill="x", pady=8)
            inner = ttk.Frame(row, padding=12)
            inner.pack(fill="x")
            ttk.Label(inner, text=art.start_url, style="Heading.TLabel").pack(anchor="w")
            meta = f"depth {art.scan_depth}  ·  {len(art.pages)} pages  ·  {format_bytes(art.bytes)}"
            ttk.Label(inner, text=meta, style="Muted.TLabel").pack(anchor="w", pady=(4, 10))
            actions = ttk.Frame(inner)
            actions.pack(fill="x")
            ttk.Button(actions, text="Open", style="Ghost.TButton", command=lambda a=art: self.open_copy(a)).pack(
                side="left", padx=(0, 8)
            )
            ttk.Button(
                actions, text="Show in folder", style="Ghost.TButton", command=lambda a=art: self.open_folder(a)
            ).pack(side="left", padx=(0, 8))
            ttk.Button(
                actions, text="Scan deeper", style="Accent.TButton", command=lambda a=art: self.continue_scan(a)
            ).pack(side="left", padx=(0, 8))
            ttk.Button(actions, text="Delete", style="Ghost.TButton", command=lambda a=art: self.remove_copy(a)).pack(
                side="left"
            )

    def open_copy(self, art: Artifact) -> None:
        if not art.copy_dir:
            self.log("No local copy on disk yet. Open Scan deeper or make a copy first.")
            return
        home = _home_file(Path(art.copy_dir))
        if home is None:
            self.log(f"No index.html in {art.copy_dir}")
            return
        webbrowser.open(home.as_uri())
        self.log(f"Opened {home}")

    def open_folder(self, art: Artifact) -> None:
        path = Path(art.copy_dir) if art.copy_dir else DEFAULT_OUT
        if not path.exists():
            self.log(f"Folder missing: {path}")
            return
        _open_path(path)
        self.log(f"Opened folder {path}")

    def remove_copy(self, art: Artifact) -> None:
        if not messagebox.askyesno(APP_NAME, "Delete this saved copy?"):
            return
        delete_artifact(art)
        self.log(f"Deleted {art.start_url}")
        self._refresh_library()

    def continue_scan(self, art: Artifact) -> None:
        self._artifact = art
        self._continuing = True
        self.url_var.set(art.start_url)
        nxt = min(4, int(art.scan_depth) + 1)
        self.depth_var.set(str(nxt))
        if art.copy_dir:
            self.out_var.set(str(Path(art.copy_dir).parent))
        meta = art.meta or {}
        self.orig_doc_var.set(str(meta.get("original_documentation") or art.start_url))
        self.download_for_var.set(str(meta.get("downloaded_for") or "personal use"))
        self.license_var.set(str(meta.get("license") or "Unknown / not stated"))
        self.license_url_var.set(str(meta.get("license_url") or ""))
        self.modified_var.set(bool(meta.get("modified")))
        self.modification_var.set(str(meta.get("modification") or ""))
        self._pages = []
        self._checks = []
        self._placeholder()
        for data in art.pages:
            self._append_page(_page_from_dict(data))
        self.status_var.set(f"Ready to scan deeper (depth {nxt}). Already have {len(self._pages)} pages.")
        self.log(f"Continue {art.start_url} from depth {art.scan_depth} to {nxt}")
        self.show_scan()

    def log(self, message: str) -> None:
        if not hasattr(self, "_term"):
            return
        self._term.configure(state="normal")
        self._term.insert("end", message.rstrip() + "\n")
        self._term.see("end")
        self._term.configure(state="disabled")

    def terminal_text(self) -> str:
        if not hasattr(self, "_term"):
            return ""
        return self._term.get("1.0", "end-1c")

    def _on_ui_event(self, event: object) -> None:
        kind, payload = event  # type: ignore[misc]
        if kind == "page":
            self._append_page(payload)
        elif kind == "log":
            self.log(str(payload))
        elif kind == "scan_done":
            pages, err, stopped = payload
            self._scan_done(pages, err, stopped)
        elif kind == "copy_progress":
            n, nbytes = payload
            self.status_var.set(f"Copying… {n} files, {format_bytes(nbytes)}")
        elif kind == "copy_done":
            dest, n, nbytes, err, meta = payload  # type: ignore[misc]
            self._copy_done(dest, n, nbytes, err, meta)

    def _on_canvas_size(self, event) -> None:
        width = max(event.width, self._list.winfo_reqwidth())
        self._canvas.itemconfigure(self._list_window, width=width)

    def _placeholder(self) -> None:
        for child in self._list.winfo_children():
            child.destroy()
        self._header_built = False
        ttk.Label(
            self._list,
            text="Nothing scanned yet. Same-site pages will show here with depth.",
            style="Muted.TLabel",
        ).pack(anchor="w", padx=16, pady=20)

    def on_browse(self) -> None:
        initial = self.out_var.get().strip() or None
        path = choose_directory(initial=initial)
        if path:
            self.out_var.set(str(path))

    def on_cancel(self) -> None:
        self._cancel.set()
        self.status_var.set("Stopping…")
        self.log("Stop requested. Waiting for the current page, then finishing.")
        self.cancel_btn.configure(state="disabled")

    def select_all(self) -> None:
        for var in self._checks:
            var.set(True)
        self._sync_copy()

    def select_none(self) -> None:
        for var in self._checks:
            var.set(False)
        self._sync_copy()

    def _selected_urls(self) -> list[str]:
        return [page.url for page, var in zip(self._pages, self._checks) if var.get()]

    def _sync_copy(self) -> None:
        if self._busy:
            return
        self.copy_btn.configure(state="normal" if self._selected_urls() else "disabled")

    def _set_busy(self, busy: bool, *, scanning: bool = False) -> None:
        self._busy = busy
        self._mode = "scan" if scanning and busy else ("copy" if busy else "")
        self.scan_btn.configure(state="disabled" if busy else "normal")
        self.cancel_btn.configure(state="normal" if scanning and busy else "disabled")
        if busy:
            self.copy_btn.configure(state="disabled")
        else:
            self._sync_copy()

    def _ensure_header(self) -> None:
        if self._header_built:
            return
        for child in self._list.winfo_children():
            child.destroy()
        header = tk.Frame(self._list, bg=BG)
        header.pack(fill="x", padx=12, pady=(8, 0))
        for text, width in ((" ", 4), ("Depth", 8), ("Title", 28), ("Path", 28)):
            tk.Label(
                header, text=text, bg=BG, fg=MUTED, font=(self._font, 9, "bold"), anchor="w", width=width
            ).pack(side="left")
        self._header_built = True

    def _append_page(self, page: DiscoveredPage) -> None:
        if any(existing.url == page.url for existing in self._pages):
            return
        self._ensure_header()
        self._pages.append(page)
        row = tk.Frame(self._list, bg=BG)
        row.pack(fill="x", padx=12, pady=2)
        var = tk.BooleanVar(value=True)
        self._checks.append(var)
        ttk.Checkbutton(row, variable=var, command=self._sync_copy).pack(side="left")
        tk.Label(row, text=str(page.depth), bg=BG, fg=MUTED, width=6, anchor="w", font=(self._font, 11, "bold")).pack(
            side="left"
        )
        tk.Label(
            row, text=page.title or page.path, bg=BG, fg=INK, width=28, anchor="w", font=(self._font, 11, "bold")
        ).pack(side="left")
        tk.Label(row, text=page.path, bg=BG, fg=MUTED, font=(self._mono, 10), anchor="w").pack(
            side="left", fill="x", expand=True
        )
        n = len(self._pages)
        self.status_var.set(f"Scanning… {n} page{'s' if n != 1 else ''} so far.")
        self.log(f"found  d={page.depth}  {page.path}")
        self._canvas.configure(scrollregion=self._canvas.bbox("all"))
        self._canvas.yview_moveto(1.0)
        self.root.update_idletasks()

    def on_scan(self) -> None:
        url = self.url_var.get().strip()
        if not url.startswith(("http://", "https://")):
            self.status_var.set("URL must start with http:// or https://")
            return
        if not self.orig_doc_var.get().strip():
            self.orig_doc_var.set(url)
        try:
            depth = max(0, min(int(self.depth_var.get()), 4))
        except ValueError:
            depth = 1
        self._cancel.clear()
        known = list(self._pages) if self._continuing and self._pages else None
        if not known:
            self._pages = []
            self._checks = []
            self._placeholder()
        self._set_busy(True, scanning=True)
        self.status_var.set("Scanning…")
        self.log(f"Scan started  {url}  depth={depth}" + ("  (continue)" if known else ""))

        def on_page(page: DiscoveredPage) -> None:
            self._pump.post(("page", page))

        def on_fetch(fetch_url: str) -> None:
            self._pump.post(("log", f"fetch  {fetch_url}"))

        def work() -> None:
            try:
                pages = discover(
                    url,
                    max_depth=depth,
                    cancel=self._cancel,
                    on_page=on_page,
                    on_fetch=on_fetch,
                    known=known,
                )
                err = ""
            except Exception as exc:
                pages = []
                err = str(exc)
            stopped = self._cancel.is_set()
            self._pump.post(("scan_done", (pages, err, stopped)))

        threading.Thread(target=work, daemon=True).start()

    def _persist_scan(self, depth: int) -> None:
        pages = [_page_to_dict(p) for p in self._pages]
        if self._artifact is None:
            self._artifact = Artifact(
                id=uuid.uuid4().hex[:12],
                start_url=self.url_var.get().strip(),
                scan_depth=depth,
                pages=pages,
            )
        else:
            self._artifact.pages = pages
            self._artifact.scan_depth = max(self._artifact.scan_depth, depth)
        self._artifact.meta = self._build_metadata(pages=len(pages))
        save_artifact(self._artifact)

    def _scan_done(self, pages: list[DiscoveredPage], err: str, stopped: bool) -> None:
        self._set_busy(False)
        if err:
            self.status_var.set(err)
            self.log(f"error  {err}")
            return
        n = len(self._pages) or len(pages)
        if n == 0:
            self._placeholder()
            self.status_var.set("No same-site pages found.")
            self.log("Scan finished. No same-site pages found.")
            return
        try:
            depth = int(self.depth_var.get())
        except ValueError:
            depth = 1
        self._persist_scan(depth)
        self._continuing = True
        if stopped:
            msg = f"Scan stopped. Finished. {n} page{'s' if n != 1 else ''} kept. Tick what to copy."
            self.log(f"Scan stopped. Finished. Kept {n} page{'s' if n != 1 else ''}.")
        else:
            msg = f"Scan finished. {n} page{'s' if n != 1 else ''} found. Tick what to copy."
            self.log(f"Scan finished. {n} page{'s' if n != 1 else ''} found.")
        self.status_var.set(msg)
        self._sync_copy()

    def on_copy(self) -> None:
        urls = self._selected_urls()
        if not urls:
            return
        out = Path(self.out_var.get().strip() or DEFAULT_OUT).expanduser()
        host = urlparse(urls[0]).hostname or "site"
        dest = out / host
        include_assets = bool(self.assets_var.get())
        meta = self._build_metadata(pages=len(urls))
        if self.license_var.get() == "Other" and not meta["license_url"]:
            self.status_var.set("Choose a license, or enter a license URL for Other.")
            self.log("Copy blocked: license URL is required for Other.")
            return
        self._set_busy(True, scanning=False)
        self.status_var.set(f"Copying {len(urls)} page{'s' if len(urls) != 1 else ''}…")
        self.log(f"Copy started  {len(urls)} pages  assets={'on' if include_assets else 'off'}  -> {dest}")

        def on_progress(n: int, nbytes: int) -> None:
            self._pump.post(("copy_progress", (n, nbytes)))

        def work() -> None:
            try:
                report = copy_pages(urls, dest, include_assets=include_assets, on_progress=on_progress)
                err = ""
                n = len(report.files)
                nbytes = report.bytes
            except Exception as exc:
                err = str(exc)
                n = 0
                nbytes = 0
            self._pump.post(("copy_done", (dest, n, nbytes, err, meta)))

        threading.Thread(target=work, daemon=True).start()

    def _copy_done(self, dest: Path, n: int, nbytes: int, err: str, meta: dict) -> None:
        self._set_busy(False)
        if err:
            self.status_var.set(err)
            self.log(f"error  {err}")
            return
        size = format_bytes(nbytes)
        self.status_var.set(f"Saved {n} file{'s' if n != 1 else ''} ({size}) to {dest}")
        self.log(f"Copy finished. {n} files, {size} -> {dest}")
        self.log(f"Metadata written to {dest / FILENAME}")
        if self._artifact is not None:
            self._artifact.copy_dir = str(dest)
            self._artifact.bytes = nbytes
            self._artifact.meta = meta
            save_artifact(self._artifact)


def run_gui() -> None:
    install_fonts()
    root = tk.Tk()
    LocalScraperApp(root)
    root.mainloop()
