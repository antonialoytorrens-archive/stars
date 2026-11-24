"""Software Heritage API client (stdlib urllib)."""

from __future__ import annotations

import contextlib
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass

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
    enc = urllib.parse.quote(original_url, safe="")
    return f"https://archive.softwareheritage.org/browse/origin/?origin_url={enc}"


def check_origin(
    original_url: str,
    bearer_token: str | None = None,
    timeout: float = 30.0,
) -> SwhResult:
    enc = urllib.parse.quote(original_url, safe="")
    url = f"{SWH_API_BASE}/origin/{enc}/get/"
    headers = {"Accept": "application/json", "User-Agent": "stars/0.1"}
    if bearer_token:
        headers["Authorization"] = f"Bearer {bearer_token}"
    req = urllib.request.Request(url, headers=headers, method="GET")
    result = SwhResult()
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            result.http_status = resp.status
            remaining = resp.headers.get("x-ratelimit-remaining")
            if remaining is not None:
                try:
                    result.rate_remaining = int(remaining)
                except ValueError:
                    result.rate_remaining = None
            if resp.status == 200:
                result.status = SWH_ARCHIVED
                # consume body
                resp.read()
            else:
                result.status = SWH_UNKNOWN
    except urllib.error.HTTPError as exc:
        result.http_status = exc.code
        remaining = exc.headers.get("x-ratelimit-remaining") if exc.headers else None
        if remaining is not None:
            try:
                result.rate_remaining = int(remaining)
            except ValueError:
                result.rate_remaining = None
        if exc.code == 404:
            result.status = SWH_NOT_FOUND
            with contextlib.suppress(Exception):
                exc.read()
        else:
            result.status = SWH_UNKNOWN
    except urllib.error.URLError:
        result.status = SWH_UNKNOWN
    return result


def status_label(status: int) -> str:
    if status == SWH_ARCHIVED:
        return "archived"
    if status == SWH_NOT_FOUND:
        return "not_found"
    return "unknown"
