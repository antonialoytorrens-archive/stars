"""Software Heritage API client (httpx)."""

from __future__ import annotations

from dataclasses import dataclass
from urllib.parse import quote

import httpx

SWH_API_BASE = "https://archive.softwareheritage.org/api/1"

SWH_UNKNOWN = 0
SWH_ARCHIVED = 1
SWH_NOT_FOUND = 2


@dataclass
class SwhResult:
    status: int = SWH_UNKNOWN
    rate_remaining: int | None = None
    http_status: int = 0


def browse_url(original_url: str) -> str:
    enc = quote(original_url, safe="")
    return f"https://archive.softwareheritage.org/browse/origin/?origin_url={enc}"


def check_origin(
    original_url: str,
    bearer_token: str | None = None,
    timeout: float = 30.0,
) -> SwhResult:
    enc = quote(original_url, safe="")
    url = f"{SWH_API_BASE}/origin/{enc}/get/"
    headers = {"Accept": "application/json", "User-Agent": "stars/0.1"}
    if bearer_token:
        headers["Authorization"] = f"Bearer {bearer_token}"
    result = SwhResult()
    try:
        with httpx.Client(timeout=timeout, follow_redirects=True) as client:
            resp = client.get(url, headers=headers)
        result.http_status = resp.status_code
        remaining = resp.headers.get("x-ratelimit-remaining")
        if remaining is not None:
            try:
                result.rate_remaining = int(remaining)
            except ValueError:
                result.rate_remaining = None
        if resp.status_code == 200:
            result.status = SWH_ARCHIVED
        elif resp.status_code == 404:
            result.status = SWH_NOT_FOUND
        else:
            result.status = SWH_UNKNOWN
    except httpx.HTTPError:
        result.status = SWH_UNKNOWN
    return result


def status_label(status: int) -> str:
    if status == SWH_ARCHIVED:
        return "archived"
    if status == SWH_NOT_FOUND:
        return "not_found"
    return "unknown"
