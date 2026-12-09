# Local Scraper

A local app: scan a site, see its subpages, choose how deep to go, and optionally pull assets (CSS, images, fonts) into a folder you can open offline.

## Run

```
python -m venv .venv
source .venv/bin/activate
pip install -e .
local-scraper
```

Opens http://127.0.0.1:8765/

1. Paste a start URL.
2. Pick scan depth (this page only, through four clicks).
3. Scan — same-host pages show up with title, path, and depth.
4. Tick the pages you want (select all / none if needed).
5. Toggle **Get assets from the page** for CSS/images/fonts, or leave it off for HTML only.
6. Make local copy. Files land under `~/Local-Scraper-copies/<host>/`.

`local-scraper --port 9000 --no-browser` if you want to open the URL yourself.

## How it works

Scan lists HTML pages only. Copy writes the pages you ticked. If assets are on, it also fetches what those pages reference, then rewrites links so the copy works without the network.

v1 does not run JavaScript. Sites that are empty without a browser will look empty.

Details: [ARCHITECTURE.md](ARCHITECTURE.md)

## Policy

Only copy sites you own or have permission to copy. Respect robots.txt, rate limits, and copyright.
