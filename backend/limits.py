"""Limits on how often one player, one network and the whole site can use the game."""
from __future__ import annotations

import ipaddress
import math
import os
import time
from typing import Dict, Optional, Tuple

from fastapi import HTTPException, Request

INDIA_OFFSET_SECONDS = 5.5 * 60 * 60


class RateLimiter:
    """Allows a few quick tries, then hands out new ones at a steady pace."""

    def __init__(self, burst: int, per_seconds: float) -> None:
        self.burst, self.rate = burst, burst / per_seconds
        self.buckets: Dict[str, Tuple[float, float]] = {}  # key -> tries left, and when that was counted

    def _left(self, key: str, now: float) -> float:
        left, counted_at = self.buckets.get(key, (self.burst, now))
        return min(self.burst, left + (now - counted_at) * self.rate)

    def check(self, key: Optional[str]) -> None:
        """Use up one try, or refuse with a 429. A visitor we can't tell apart (None) is let through."""
        if key is None:
            return
        now = time.monotonic()
        left = self._left(key, now)
        if left < 1:
            wait = math.ceil((1 - left) / self.rate)
            raise HTTPException(429, f"Too fast! Try again in {wait}s.", headers={"Retry-After": str(wait)})
        self.buckets[key] = (left - 1, now)

    def tidy(self) -> None:
        """Forget everyone who has all their tries back."""
        now = time.monotonic()
        for key in [k for k in self.buckets if self._left(k, now) >= self.burst]:
            del self.buckets[key]


class DailyCap:
    """A total for the whole site, starting again at midnight in India. 0 means no cap."""

    def __init__(self, most: int) -> None:
        self.most, self.day, self.used = most, 0, 0

    def check(self) -> None:
        today = int((time.time() + INDIA_OFFSET_SECONDS) // 86400)
        if today != self.day:
            self.day, self.used = today, 0
        if self.most and self.used >= self.most:
            raise HTTPException(429, "The game has checked all the songs it can today. Come back tomorrow!")
        self.used += 1


def visitor_ip(request: Request) -> Optional[str]:
    """The visitor's network, or None if only a proxy's address is known.

    Render sits behind Cloudflare, which sets CF-Connecting-IP itself. X-Forwarded-For can be faked,
    and anywhere else so can CF-Connecting-IP, so neither is used there.
    """
    if os.getenv("RENDER"):
        address = request.headers.get("cf-connecting-ip", "")
    else:
        address = request.client.host if request.client else ""
    try:
        ip = ipaddress.ip_address(address)
    except ValueError:
        return None
    if not ip.is_global:
        return None
    # One home gets a whole /64 of IPv6 addresses, so they count as one.
    return str(ipaddress.ip_network(f"{ip}/64", strict=False)) if ip.version == 6 else str(ip)
