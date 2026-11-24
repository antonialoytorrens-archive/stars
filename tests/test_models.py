"""Model layer tests."""

from __future__ import annotations

from pathlib import Path

import pytest
from stars import swh_client
from stars.db import UNCATEGORIZED, db_connection
from stars.models import category as category_model
from stars.models import source as source_model
from stars.models import swh_cache
from stars.models import user as user_model


def test_user_and_categories(tmp_path: Path):
    db = tmp_path / "t.db"
    with db_connection(db) as conn:
        user_model.create(conn, "u", "password123")
        with pytest.raises(RuntimeError):
            user_model.create(conn, "v", "password123")
        assert user_model.authenticate(conn, "u", "password123")
        assert not user_model.authenticate(conn, "u", "nope")
        user_model.update_profile(conn, "u", new_username="admin2")
        assert user_model.get(conn, "admin2") is not None

        slug = category_model.create(conn, "Games", "fun", "#aabbcc")
        assert slug == "games"
        category_model.update(
            conn, slug, name="Games!", description="x", color="#112233"
        )
        assert category_model.get(conn, slug)["name"] == "Games!"
        css = category_model.css(conn)
        assert "cat-games" in css
        with pytest.raises(ValueError):
            category_model.delete(conn, UNCATEGORIZED)
        category_model.delete(conn, slug)
        assert category_model.get(conn, slug) is None


def test_sources_search_bulk(tmp_path: Path):
    db = tmp_path / "t.db"
    with db_connection(db) as conn:
        category_model.create(conn, "Editor", color="#010101")
        a = source_model.create(
            conn,
            "https://github.com/mapeditor/tiled",
            description="tilemap",
            categories=["editor"],
        )
        b = source_model.create(
            conn,
            "https://github.com/libsdl-org/SDL",
            name="SDL",
            categories=[],
        )
        assert a.startswith("github")
        result = source_model.search(conn, q="tile", page=1, per_page=10)
        assert result["total"] == 1
        unc = source_model.search(conn, category=UNCATEGORIZED)
        assert any(i["slug"] == b for i in unc["entries"])
        source_model.add_category_many(conn, [b], "editor")
        assert "editor" in source_model.categories_for(conn, b)
        new_slug = source_model.update(
            conn,
            a,
            original_url="https://github.com/mapeditor/tiled-qt",
            name="Tiled",
        )
        assert new_slug != a
        source_model.delete_many(conn, [new_slug, b])
        assert source_model.search(conn)["total"] == 0


def test_swh_cache(tmp_path: Path):
    db = tmp_path / "t.db"
    with db_connection(db) as conn:
        source_model.create(conn, "https://example.com/repo")
        swh_cache.set_status(conn, "https://example.com/repo", swh_client.SWH_ARCHIVED)
        assert (
            swh_cache.status_for(conn, "https://example.com/repo")
            == swh_client.SWH_ARCHIVED
        )
        swh_cache.set_status(conn, "https://example.com/repo", swh_client.SWH_ARCHIVED)
        row = swh_cache.get(conn, "https://example.com/repo")
        assert row["check_count"] >= 1
        due = swh_cache.list_due(conn, now=10**12)
        assert due
