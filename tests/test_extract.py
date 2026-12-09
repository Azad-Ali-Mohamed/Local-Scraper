from local_scraper.extract import extract


HTML = """
<html>
  <head>
    <link rel="stylesheet" href="/static/app.css">
    <link rel="icon" href="/favicon.ico">
  </head>
  <body>
    <a href="/about">About</a>
    <a href="https://example.com/team">Team</a>
    <a href="https://other.test/out">Leave</a>
    <a href="#top">Fragment</a>
    <img src="/img/logo.png">
    <script src="/js/app.js"></script>
  </body>
</html>
""".encode()


def test_extract_finds_same_page_links_and_assets():
    found = extract(HTML, "text/html", "https://example.com/")
    pairs = {(item.url, item.kind) for item in found}
    assert ("https://example.com/about", "html") in pairs
    assert ("https://example.com/team", "html") in pairs
    assert ("https://example.com/static/app.css", "css") in pairs
    assert ("https://example.com/img/logo.png", "img") in pairs
    assert ("https://example.com/js/app.js", "script") in pairs


def test_extract_drops_fragments_and_keeps_absolute_urls():
    found = extract(HTML, "text/html", "https://example.com/")
    urls = {item.url for item in found}
    assert "https://other.test/out" in urls
    assert not any("#" in item.url for item in found)
