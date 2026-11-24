"""Lightweight performance sanity checks."""

from __future__ import annotations

import time
from pathlib import Path

from stars.db import db_connection
from stars.models import category as category_model
from stars.models import source as source_model


def test_bulk_insert_and_search_perf(tmp_path: Path):
    db = tmp_path / "perf.db"
    n = 500
    with db_connection(db) as conn:
        category_model.create(conn, "Perf", color="#000000")
        t0 = time.perf_counter()
        for i in range(n):
            source_model.create(
                conn,
                f"https://example.com/perf/{i}",
                description=f"item {i}",
                categories=["perf"] if i % 2 == 0 else [],
            )
        insert_s = time.perf_counter() - t0
        t1 = time.perf_counter()
        result = source_model.search(conn, q="item 1", per_page=50)
        search_s = time.perf_counter() - t1
        t2 = time.perf_counter()
        source_model.add_category_many(
            conn, source_model.matching_slugs(conn, category=None), "perf"
        )
        bulk_s = time.perf_counter() - t2

    # Generous bounds for CI / slow hosts; primarily a regression alarm.
    assert insert_s < 15.0, f"insert too slow: {insert_s:.2f}s"
    assert search_s < 1.0, f"search too slow: {search_s:.2f}s"
    assert bulk_s < 2.0, f"bulk too slow: {bulk_s:.2f}s"
    assert result["total"] >= 1
