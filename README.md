# Local Scrape

v1.2 desktop app: scan a site, pick pages, save a local copy, and come back later to open it or scan deeper.

## Run

```
python -m venv .venv
source .venv/bin/activate
pip install -e .
local-scraper
```

Home: New scan or My copies.

1. Paste a start URL and scan depth.
2. Scan — pages appear live. Stop keeps what you have.
3. Tick pages, optionally get assets, Browse for a folder, Make local copy (shows size).
4. My copies: open the saved site, show in the file manager, delete, or scan deeper.

Default folder is `~/Local-Scraper-copies`.

## Policy

Only copy sites you own or have permission to copy.
