#!/usr/bin/env python3
"""Periodic Software Heritage sweep with exponential backoff."""

from __future__ import annotations

import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from stars import swh_client  # noqa: E402
from stars.config import Config  # noqa: E402
from stars.db import db_connection  # noqa: E402
from stars.models import swh_cache  # noqa: E402


def run(cfg: Config | None = None) -> int:
    cfg = cfg or Config()
    cfg.ensure_dirs()
    checked = 0
    with db_connection(cfg.database) as conn:
        due = swh_cache.list_due(conn)
        for row in due:
            url = row["original_url"]
            result = swh_client.check_origin(url, bearer_token=cfg.swh_api_token)
            if result.status == swh_client.SWH_UNKNOWN and result.http_status not in (
                200,
                404,
            ):
                # network / rate issues: stop the pass
                if result.rate_remaining is not None and result.rate_remaining <= 1:
                    break
                continue
            swh_cache.set_status(conn, url, result.status)
            checked += 1
            if result.rate_remaining is not None and result.rate_remaining <= 1:
                break
            time.sleep(0.2)
    print(f"swh_checker: updated {checked} origin(s)")
    return 0


def main(argv: list[str] | None = None) -> int:
    return run()


if __name__ == "__main__":
    raise SystemExit(main())
