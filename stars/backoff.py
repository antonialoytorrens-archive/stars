"""Exponential backoff for SWH checker."""

from __future__ import annotations

BASE_SEC = 24 * 60 * 60
MAX_SEC = 90 * 24 * 60 * 60


def interval(count: int) -> int:
    value = BASE_SEC
    for _ in range(max(0, count)):
        if value >= MAX_SEC // 2:
            return MAX_SEC
        value *= 2
    return min(value, MAX_SEC)


def is_due(checked_at: int, count: int, now: int) -> bool:
    if checked_at == 0:
        return True
    return now >= checked_at + interval(count)
