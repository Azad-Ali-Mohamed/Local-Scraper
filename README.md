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
3. Drag the divider between the form and the list to resize them; the window can go down to 720x500.
4. Tick pages, optionally get assets, Browse for a folder, Make local copy (shows size).
5. My copies: open the saved site, show in the file manager, delete, or scan deeper.

Every copied folder gets `LOCAL-SCRAPE-METADATA.json` with the source URL, original documentation, license and license URL, what the copy was downloaded for (personal use, education or research, internal business use, commercial use, public sharing, other), whether it was modified, and a modification note. Pick the license and purpose before copying; an unknown license is allowed but its URL is left blank.

Default folder is `~/Local-Scraper-copies`.

## Policy

Only copy sites you own or have permission to copy.
