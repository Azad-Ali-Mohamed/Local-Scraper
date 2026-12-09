# Local Scraper architecture

Goal: turn a start URL into a directory you can open in a browser with no network.

This is a **bounded site mirror**, not a general-purpose data scraper. It copies pages and the assets those pages need. It does not log in, fill forms, or dump APIs unless we add that later as an explicit mode.

## Design constraints

1. Same-origin by default. Query strings stay part of the URL key. Cross-origin assets (CDNs, fonts) are optional and capped.
2. No JavaScript execution in v1. Parse HTML/CSS only. A later `renderer` adapter can fetch via Playwright.
3. Resume-safe. Job state lives in SQLite next to the mirror so a crash does not start over.
4. Offline-first output. After a file is stored, links inside it are rewritten to relative local paths.
5. Polite. robots.txt, crawl-delay, max concurrency, max pages, max bytes, max depth.

## Pipeline

```
                    +-----------+
  start URL ------> |  Config   |  depth, host policy, rate, out dir
                    +-----+-----+
                          |
                    +-----v-----+
                    |   Job     |  SQLite: queued / fetched / failed
                    +-----+-----+
                          |
          +---------------+---------------+
          |                               |
    +-----v-----+                   +-----v------+
    | Frontier  |  dequeue URL      |  Server    |  optional preview
    +-----+-----+                   +------------+
          |
    +-----v-----+
    |  Robots   |  allow / delay
    +-----+-----+
          |
    +-----v-----+
    |  Fetcher  |  httpx, retries, backoff, timeout
    +-----+-----+
          |
    +-----v-----+
    |   Store   |  URL -> path under out/, write bytes + headers
    +-----+-----+
          |
    +-----v-----+
    |  Extract  |  HTML href/src/srcset, CSS url(), @import
    +-----+-----+
          |
    +-----v-----+
    |  Rewrite  |  point links at local files
    +-----+-----+
          |
          +-----> Frontier.enqueue(new urls)
```

Each box is a module with a narrow interface. The job runner is the only place that knows the full loop.

## Components

### Config

Immutable settings for one run:

- `start_url`
- `out_dir`
- `max_depth`, `max_pages`, `max_bytes`
- `same_host` (default true)
- `include_assets_cross_origin` (default true, with a separate cap)
- `include_js` (default false in v1)
- `concurrency`, `delay_s`, `timeout_s`
- `user_agent`
- `respect_robots` (default true)

### Job

Owns SQLite tables:

- `urls(url, status, depth, content_type, path, error, updated_at)`
- `job(id, start_url, created_at, finished_at)`

Statuses: `queued`, `in_progress`, `done`, `skipped`, `failed`.

Resume = reopen the DB and keep dequeuing `queued` / retrying `failed`.

### Frontier

In-memory queue backed by the DB.

Decides *whether* a URL may be crawled:

- scheme is http/https
- host matches policy
- depth <= max
- not already seen
- not excluded by suffix (e.g. `.zip`, `.mp4` until we opt in)
- robots allow

Normalization:

- lowercase host
- drop `#fragment`
- collapse default ports
- keep query string (it changes content)
- trailing-slash policy: store both keys if they differ on disk, but treat `/a` and `/a/` as one URL after redirect

### Fetcher

Sync or async HTTP client (httpx). Responsibilities:

- GET with timeout
- follow redirects, record the final URL as canonical
- retry 429/5xx with Retry-After
- honor crawl-delay
- cap body size
- return `FetchResult(url, status, headers, body)`

No parsing here.

### Robots

Fetch `/robots.txt` once per host. Cache. `can_fetch(user_agent, url)` plus optional crawl-delay.

If robots.txt is missing, allow. If it cannot be fetched, fail closed only when `respect_robots` is true *and* the error is 403; otherwise allow with a warning.

### Store

Map URL -> filesystem path under `out_dir`.

Rules:

- `https://example.com/` -> `out/example.com/index.html`
- `https://example.com/css/app.css` -> `out/example.com/css/app.css`
- query string hashed or encoded into the filename so `page?id=1` and `page?id=2` do not collide
- never write outside `out_dir` (reject `..`)
- save a sidecar or DB row with original URL + content-type

HTML without a suffix becomes `index.html` in a directory named after the path.

### Extract

Input: bytes + content-type + base URL.
Output: list of absolute URLs plus the kind (`html`, `css`, `img`, `font`, `script`, `other`).

Sources:

- HTML: `a[href]`, `link[href]`, `img[src]`, `srcset`, `script[src]`, `source[src]`, `video/audio[src]`, `form[action]` (record, do not POST)
- CSS: `url(...)`, `@import`

Do not execute JS. Do not scrape `data:` URLs.

### Rewrite

After extract, rewrite the saved file so offline navigation works:

- page links -> relative paths to other mirrored HTML
- assets -> relative paths to mirrored files
- leave unfetched or skipped URLs as original (or mark them) so we do not invent 404s

Rewrite is a second pass over files that contain URLs (HTML, CSS). Images are stored as-is.

### Server

Tiny static file server over `out_dir` so `local-scraper serve ./mirror` opens the copy. Optional. Opening `index.html` on disk should also work after rewrite.

## Data flow for one URL

1. Job dequeues `https://example.com/about`
2. Robots allow
3. Fetcher GET
4. Store writes `out/example.com/about/index.html`
5. Extract finds `/css/site.css` and `/img/logo.png`
6. Rewrite turns those into `../css/site.css` and `../img/logo.png`
7. Frontier enqueues the two assets (depth + 0 for assets, or same depth) and any same-host HTML links (depth + 1)

Assets do not increment depth the same way pages do: an image on a depth-3 page is still fetched. HTML links increment depth.

## Concurrency

Worker pool (N = `concurrency`). Each worker:

```
while url := frontier.next():
    fetch -> store -> extract -> rewrite -> enqueue
```

Shared state (frontier, sqlite) is serialized with a lock or by using SQLite WAL and one writer.

v1 can be single-threaded if that keeps the first version honest. Concurrency is an interface, not a requirement to ship.

## What v1 will not do

- Headless Chrome / SPA hydration
- Auth cookies, logins, paywalls
- POST, GraphQL dumps, sitemap-only crawls (sitemap.xml can be an extra seed later)
- Unlimited cross-domain recursion
- Changing site content after download (it is a snapshot)

## v2 hooks (keep the seams)

```
Fetcher = HttpFetcher | BrowserFetcher
```

`BrowserFetcher` would return rendered HTML for HTML routes only, then the same extract/rewrite/store path applies. Do not mix rendering into Extract.

## Failure model

| Case | Action |
|------|--------|
| 404/410 | mark skipped, do not retry |
| 429/503 | retry with backoff, then failed |
| robots deny | skipped |
| too large | skipped, log size |
| parse error | keep raw file, skip extract |
| disk full | stop job |

## Testing

- Unit: URL normalization, path mapping, CSS/HTML extract, rewrite on fixtures
- Integration: crawl a tiny local http.server fixture, assert file tree + rewritten links
- No live crawl of third-party sites in CI

## Module map

| Module | Owns |
|--------|------|
| `config.py` | flags and defaults |
| `job.py` | loop, sqlite, progress |
| `frontier.py` | queue + policy |
| `fetcher.py` | HTTP |
| `robots.py` | robots.txt |
| `store.py` | paths + writes |
| `extract.py` | URL discovery |
| `rewrite.py` | offline links |
| `server.py` | preview |
| `cli.py` | argparse |

The job runner imports these. They do not import the CLI.

## Application

`local-scraper` opens a desktop window. `--web` is the loopback UI.

1. Discover (`discover.py`) walks same-host HTML up to the chosen depth and returns title/path/depth.
2. The user ticks pages and sets **Get assets from the page**.
3. **Save copy to** uses a native folder picker (`folders.py`).
4. Copy (`copy_job.py`) fetches only those pages, optionally their assets, and rewrites links.

The UI does not auto-download the whole site.
