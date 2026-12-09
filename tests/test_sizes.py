from local_scraper.sizes import format_bytes


def test_format_bytes_uses_kb_and_mb():
    assert format_bytes(0) == "0 B"
    assert format_bytes(500) == "500 B"
    assert format_bytes(2048) == "2.0 KB"
    assert format_bytes(2 * 1024 * 1024) == "2.0 MB"
