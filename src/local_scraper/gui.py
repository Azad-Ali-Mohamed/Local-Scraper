"""Desktop window for scanning a site and copying selected pages."""

from __future__ import annotations

import threading
import tkinter as tk
from pathlib import Path
from tkinter import ttk
from urllib.parse import urlparse

from local_scraper.copy_job import copy_pages
from local_scraper.discover import DiscoveredPage, discover
from local_scraper.folders import choose_directory
from local_scraper.typeface import FAMILY, FAMILY_MONO, install_fonts
from local_scraper.ui_pump import UiPump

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
    title = (family, 16, "bold")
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
        padding=(14, 8),
        borderwidth=0,
    )
    style.map("Accent.TButton", background=[("active", ACCENT_HOVER), ("disabled", "#99b6fe")])
    style.configure(
        "Ghost.TButton",
        background=BG,
        foreground=INK,
        font=font,
        padding=(12, 7),
        borderwidth=1,
        relief="solid",
    )
    style.map("Ghost.TButton", background=[("active", "#f4f7ff")])
    style.configure("TSeparator", background=LINE)
    root._ls_font = family
    root._ls_mono = mono


class LocalScraperApp:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title("Local Scraper")
        self.root.geometry("1080x700")
        self.root.minsize(880, 560)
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
        self.status_var = tk.StringVar(value="Paste a URL and scan to see subpages.")
        self._pages: list[DiscoveredPage] = []
        self._checks: list[tk.BooleanVar] = []
        self._busy = False
        self._mode = ""
        self._cancel = threading.Event()
        self._header_built = False

        self._build()
        self._pump = UiPump(self.root, self._on_ui_event)

    def _build(self) -> None:
        shell = ttk.Frame(self.root, padding=20)
        shell.pack(fill="both", expand=True)
        shell.columnconfigure(1, weight=1)
        shell.rowconfigure(0, weight=1)
        shell.rowconfigure(1, weight=0)

        side = ttk.Frame(shell, padding=(0, 0, 20, 0))
        side.grid(row=0, column=0, sticky="nsw")

        ttk.Label(side, text="Local Scraper", style="Title.TLabel").pack(anchor="w")
        ttk.Label(
            side,
            text="Scan a site, pick pages, save a local copy.",
            style="Muted.TLabel",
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
            text="0 = this page only. 1 = this page + links.",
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
            text="Get assets from the page  (CSS, images, fonts)",
            variable=self.assets_var,
        ).pack(anchor="w", pady=(0, 22))

        ttk.Label(side, text="Save copy to", style="Heading.TLabel").pack(anchor="w")
        path_row = ttk.Frame(side)
        path_row.pack(fill="x", pady=(10, 22))
        ttk.Entry(path_row, textvariable=self.out_var).pack(side="left", fill="x", expand=True)
        ttk.Button(path_row, text="Browse", style="Ghost.TButton", command=self.on_browse).pack(
            side="left", padx=(8, 0)
        )

        self.copy_btn = ttk.Button(
            side, text="Make local copy", style="Accent.TButton", command=self.on_copy, state="disabled"
        )
        self.copy_btn.pack(fill="x", pady=(4, 16))

        ttk.Label(side, textvariable=self.status_var, style="Muted.TLabel", wraplength=300).pack(
            anchor="w"
        )

        main = ttk.Frame(shell)
        main.grid(row=0, column=1, sticky="nsew")
        main.rowconfigure(1, weight=1)
        main.columnconfigure(0, weight=1)

        head = ttk.Frame(main)
        head.grid(row=0, column=0, sticky="ew", pady=(0, 8))
        ttk.Label(head, text="Subpages", style="Title.TLabel").pack(side="left")
        ttk.Button(head, text="Select all", style="Ghost.TButton", command=self.select_all).pack(
            side="right"
        )
        ttk.Button(head, text="Select none", style="Ghost.TButton", command=self.select_none).pack(
            side="right", padx=(0, 8)
        )

        list_wrap = tk.Frame(main, bg=LINE, highlightthickness=0)
        list_wrap.grid(row=1, column=0, sticky="nsew")
        inner = tk.Frame(list_wrap, bg=BG)
        inner.pack(fill="both", expand=True, padx=1, pady=1)

        self._canvas = tk.Canvas(inner, bg=BG, highlightthickness=0, bd=0)
        scroll = ttk.Scrollbar(inner, orient="vertical", command=self._canvas.yview)
        self._list = tk.Frame(self._canvas, bg=BG)
        self._list.bind(
            "<Configure>",
            lambda _e: self._canvas.configure(scrollregion=self._canvas.bbox("all")),
        )
        self._list_window = self._canvas.create_window((0, 0), window=self._list, anchor="nw")
        self._canvas.configure(yscrollcommand=scroll.set)
        self._canvas.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")
        self._canvas.bind("<Configure>", self._on_canvas_size)
        self._placeholder()

        term_wrap = tk.Frame(shell, bg=LINE, highlightthickness=0)
        term_wrap.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(14, 0))
        term_inner = tk.Frame(term_wrap, bg="#17171a")
        term_inner.pack(fill="both", expand=True, padx=1, pady=1)
        term_head = tk.Frame(term_inner, bg="#17171a")
        term_head.pack(fill="x")
        tk.Label(
            term_head,
            text="Status",
            bg="#17171a",
            fg="#9aa3b2",
            font=(self._mono, 9, "bold"),
            anchor="w",
        ).pack(side="left", padx=8, pady=(4, 0))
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
        self.log("Ready. Paste a URL and press Scan.")

    def _set_icon(self) -> None:
        path = ICON
        small = path.with_name("local-scraper-128.png")
        use = small if small.exists() else path
        if not use.exists():
            return
        image = tk.PhotoImage(file=str(use))
        self.root.iconphoto(True, image)
        self.root._icon_image = image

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
        elif kind == "copy_done":
            dest, n, err = payload
            self._copy_done(dest, n, err)

    def _on_canvas_size(self, event) -> None:
        self._canvas.itemconfigure(self._list_window, width=event.width)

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
                header,
                text=text,
                bg=BG,
                fg=MUTED,
                font=(self._font, 9, "bold"),
                anchor="w",
                width=width,
            ).pack(side="left")
        self._header_built = True

    def _append_page(self, page: DiscoveredPage) -> None:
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
            row,
            text=page.title or page.path,
            bg=BG,
            fg=INK,
            width=28,
            anchor="w",
            font=(self._font, 11, "bold"),
        ).pack(side="left")
        tk.Label(
            row,
            text=page.path,
            bg=BG,
            fg=MUTED,
            font=(self._mono, 10),
            anchor="w",
        ).pack(side="left", fill="x", expand=True)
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
        try:
            depth = max(0, min(int(self.depth_var.get()), 4))
        except ValueError:
            depth = 1
        self._cancel.clear()
        self._pages = []
        self._checks = []
        self._placeholder()
        self._set_busy(True, scanning=True)
        self.status_var.set("Scanning…")
        self.log(f"Scan started  {url}  depth={depth}")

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
                )
                err = ""
            except Exception as exc:
                pages = []
                err = str(exc)
            stopped = self._cancel.is_set()
            self._pump.post(("scan_done", (pages, err, stopped)))

        threading.Thread(target=work, daemon=True).start()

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
        if stopped:
            msg = f"Scan stopped. Finished. {n} page{'s' if n != 1 else ''} kept. Tick what to copy."
            self.status_var.set(msg)
            self.log(f"Scan stopped. Finished. Kept {n} page{'s' if n != 1 else ''}.")
        else:
            msg = f"Scan finished. {n} page{'s' if n != 1 else ''} found. Tick what to copy."
            self.status_var.set(msg)
            self.log(f"Scan finished. {n} page{'s' if n != 1 else ''} found.")
        self._sync_copy()

    def on_copy(self) -> None:
        urls = self._selected_urls()
        if not urls:
            return
        out = Path(self.out_var.get().strip() or DEFAULT_OUT).expanduser()
        host = urlparse(urls[0]).hostname or "site"
        dest = out / host
        include_assets = bool(self.assets_var.get())
        self._set_busy(True, scanning=False)
        self.status_var.set(f"Copying {len(urls)} page{'s' if len(urls) != 1 else ''}…")
        self.log(f"Copy started  {len(urls)} pages  assets={'on' if include_assets else 'off'}  -> {dest}")

        def work() -> None:
            try:
                saved = copy_pages(urls, dest, include_assets=include_assets)
                err = ""
                n = len(saved)
            except Exception as exc:
                err = str(exc)
                n = 0
            self._pump.post(("copy_done", (dest, n, err)))

        threading.Thread(target=work, daemon=True).start()

    def _copy_done(self, dest: Path, n: int, err: str) -> None:
        self._set_busy(False)
        if err:
            self.status_var.set(err)
            self.log(f"error  {err}")
            return
        self.status_var.set(f"Saved {n} file{'s' if n != 1 else ''} to {dest}")
        self.log(f"Copy finished. Saved {n} file{'s' if n != 1 else ''} to {dest}")


def run_gui() -> None:
    install_fonts()
    root = tk.Tk()
    LocalScraperApp(root)
    root.mainloop()
