"""Discover URLs in HTML and CSS. No JS execution."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class FoundUrl:
    url: str
    kind: str


def extract(body: bytes, content_type: str, base_url: str) -> list[FoundUrl]:
    return []
