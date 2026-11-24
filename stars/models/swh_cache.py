"""Software Heritage status cache."""

from __future__ import annotations

import sqlite3
import time

from stars import swh_client


def get(conn: sqlite3.Connection, original_url: str):
    return conn.execute(
        """
        SELECT original_url, status, checked_at, check_count
        FROM swh_cache WHERE original_url = ?
        """,
        (original_url,),
    ).fetchone()


def set_status(
    conn: sqlite3.Connection,
    original_url: str,
    status: int,
    *,
    checked_at: int | None = None,
    bump_count: bool = True,
) -> None:
    now = checked_at if checked_at is not None else int(time.time())
    row = get(conn, original_url)
    if row is None:
        conn.execute(
            """
            INSERT INTO swh_cache (original_url, status, checked_at, check_count)
            VALUES (?, ?, ?, ?)
            """,
            (original_url, status, now, 1 if bump_count else 0),
        )
    else:
        count = int(row["check_count"])
        if bump_count:
            if int(row["status"]) == status and status != swh_client.SWH_UNKNOWN:
                count += 1
            else:
                count = 0
        conn.execute(
            """
            UPDATE swh_cache
            SET status = ?, checked_at = ?, check_count = ?
            WHERE original_url = ?
            """,
            (status, now, count, original_url),
        )
    conn.commit()


def status_for(conn: sqlite3.Connection, original_url: str) -> int:
    row = get(conn, original_url)
    if row is None:
        return swh_client.SWH_UNKNOWN
    return int(row["status"])


def list_due(conn: sqlite3.Connection, now: int | None = None) -> list[sqlite3.Row]:
    from stars.backoff import is_due

    now = now if now is not None else int(time.time())
    rows = conn.execute(
        """
        SELECT s.original_url,
               COALESCE(c.status, 0) AS status,
               COALESCE(c.checked_at, 0) AS checked_at,
               COALESCE(c.check_count, 0) AS check_count
        FROM sources s
        LEFT JOIN swh_cache c ON c.original_url = s.original_url
        ORDER BY s.original_url
        """
    ).fetchall()
    return [r for r in rows if is_due(int(r["checked_at"]), int(r["check_count"]), now)]
