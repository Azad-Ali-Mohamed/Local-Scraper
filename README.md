# Local Scraper

Download a website into a browsable local copy. Same idea as HTTrack or `wget --mirror`, with a small Python pipeline you can resume, inspect, and extend.

Status: architecture + package skeleton. Crawler implementation comes next.

## What it does

Given a start URL, it walks same-origin pages, saves HTML/CSS/images/fonts (and optionally JS) to disk, rewrites links so the copy works offline, and can serve that folder locally.

It does not execute JavaScript in v1. Sites that are empty without a browser need a later Playwright/headless pass.

## Architecture (short)

```
CLI / config
    -> Job runner (progress, resume)
        -> Frontier (URL queue + seen set + policies)
            -> Fetcher (HTTP, concurrency, retries, rate limit)
                -> Store (URL -> filesystem path)
                    -> Extract (href, src, srcset, CSS url())
                        -> Rewrite (make links local)
                            -> Enqueue discovered URLs
```

Full design: [ARCHITECTURE.md](ARCHITECTURE.md)

## Layout

```
src/local_scraper/
  cli.py        entry point
  config.py     crawl limits and policies
  job.py        orchestrates one crawl
  frontier.py   queue, seen, allow/deny
  fetcher.py    HTTP client
  robots.py     robots.txt
  store.py      mirror on disk
  extract.py    find asset/page URLs
  rewrite.py    rewrite links for offline use
  server.py     optional local preview
```

## Setup (once the crawler lands)

```
python -m venv .venv
source .venv/bin/activate
pip install -e .
local-scraper https://example.com --out ./mirror
```

## Policy

Only crawl sites you own or have permission to copy. Respect robots.txt, rate limits, and copyright. This tool is for local archives, not bulk harvesting of other people's content.
