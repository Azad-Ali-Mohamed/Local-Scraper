"""robots.txt cache per host."""

from __future__ import annotations


class Robots:
    def can_fetch(self, user_agent: str, url: str) -> bool:
        return True
