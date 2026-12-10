"""Process-local development rate limiter with periodic expiry cleanup.

This remains process-local; production multi-worker deployments must use a shared store.
"""
from __future__ import annotations

import threading
import time
from collections import deque

from fastapi import HTTPException, status

from ..config import REGION_PRESENCE_RATE_PER_MINUTE

_buckets: dict[str, deque[float]] = {}
_lock = threading.Lock()
_checks = 0
_MAX_BUCKETS = 100_000


def _prune(now: float, window_s: int) -> None:
    expired: list[str] = []
    for key, bucket in _buckets.items():
        while bucket and now - bucket[0] >= window_s:
            bucket.popleft()
        if not bucket:
            expired.append(key)
    for key in expired:
        _buckets.pop(key, None)


def check_rate(key: str, limit: int = REGION_PRESENCE_RATE_PER_MINUTE, window_s: int = 60) -> None:
    global _checks
    now = time.monotonic()
    with _lock:
        bucket = _buckets.get(key)
        if bucket is None:
            if len(_buckets) >= _MAX_BUCKETS:
                _prune(now, window_s)
            if len(_buckets) >= _MAX_BUCKETS:
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail="Rate limiter capacity reached",
                )
            bucket = deque()
            _buckets[key] = bucket

        while bucket and now - bucket[0] >= window_s:
            bucket.popleft()
        if len(bucket) >= limit:
            raise HTTPException(status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail="Rate limit exceeded")
        bucket.append(now)

        _checks += 1
        if _checks % 256 == 0:
            _prune(now, window_s)
