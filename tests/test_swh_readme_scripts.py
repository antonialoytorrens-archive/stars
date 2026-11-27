"""SWH client, readme, and scripts."""

from __future__ import annotations

from pathlib import Path

import httpx
from stars import swh_client
from stars.config import Config
from stars.db import db_connection
from stars.models import category as category_model
from stars.models import source as source_model
from stars.models import swh_cache
from stars.models import user as user_model
from stars.readme import render, render_sql, write_exports


def _fake_response(status_code: int, remaining: str | None = "10"):
    headers = {}
    if remaining is not None:
        headers["x-ratelimit-remaining"] = remaining
    return httpx.Response(
        status_code, headers=headers, request=httpx.Request("GET", "http://x")
    )


def test_swh_client_http(monkeypatch):
    class FakeClient:
        def __init__(self, *a, **k):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def get(self, url, headers=None):
            return _fake_response(200)

    monkeypatch.setattr(swh_client.httpx, "Client", FakeClient)
    r = swh_client.check_origin("https://example.com/x", bearer_token="t")
    assert r.status == swh_client.SWH_ARCHIVED
    assert "softwareheritage.org" in swh_client.browse_url("https://example.com/x")
    assert swh_client.status_label(swh_client.SWH_NOT_FOUND) == "not_found"


def test_swh_client_404(monkeypatch):
    class FakeClient:
        def __init__(self, *a, **k):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def get(self, url, headers=None):
            return _fake_response(404, "5")

    monkeypatch.setattr(swh_client.httpx, "Client", FakeClient)
    r = swh_client.check_origin("https://example.com/missing")
    assert r.status == swh_client.SWH_NOT_FOUND


def test_swh_client_network_error(monkeypatch):
    class FakeClient:
        def __init__(self, *a, **k):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def get(self, url, headers=None):
            raise httpx.ConnectError("down")

    monkeypatch.setattr(swh_client.httpx, "Client", FakeClient)
    assert swh_client.check_origin("https://x").status == swh_client.SWH_UNKNOWN


def test_readme_and_export(tmp_path: Path):
    db = tmp_path / "t.db"
    export_dir = tmp_path / "public"
    with db_connection(db) as conn:
        category_model.create(conn, "Game", color="#123456")
        source_model.create(
            conn,
            "https://github.com/foo/bar",
            description="desc",
            categories=["game"],
        )
        source_model.create(conn, "https://example.com/alone")
        swh_cache.set_status(
            conn, "https://github.com/foo/bar", swh_client.SWH_ARCHIVED
        )
        text = render(conn)
        assert "Awesome Mirrors" in text
        assert "foo/bar" in text
        assert "Uncategorized" in text
        md_path, sql_path = write_exports(conn, export_dir)
    assert md_path.is_file()
    assert sql_path.is_file()


def test_sql_export_excludes_users_and_roundtrips(tmp_path: Path):
    src_db = tmp_path / "src.db"
    dst_db = tmp_path / "dst.db"
    export_dir = tmp_path / "public"

    with db_connection(src_db) as conn:
        user_model.create(conn, "admin", "password123")
        category_model.create(conn, "Tools", description="t", color="#abcdef")
        source_model.create(
            conn,
            "https://github.com/acme/widget",
            name="Widget",
            description="a tool",
            notes="note's ok",
            categories=["tools"],
        )
        swh_cache.set_status(
            conn, "https://github.com/acme/widget", swh_client.SWH_ARCHIVED
        )
        sql = render_sql(conn)
        md_path, sql_path = write_exports(conn, export_dir)

    assert "INSERT INTO users" not in sql
    assert "password_hash" not in sql
    assert "note''s ok" in sql
    assert md_path.is_file() and sql_path.is_file()
    assert sql_path.read_text(encoding="utf-8") == sql

    with db_connection(dst_db) as conn:
        user_model.create(conn, "other", "different-pass")
        conn.executescript(sql)
        sources = source_model.list_all(conn)
        assert len(sources) == 1
        assert sources[0]["original_url"] == "https://github.com/acme/widget"
        assert sources[0]["notes"] == "note's ok"
        cats = source_model.categories_for(conn, sources[0]["slug"])
        assert cats == ["tools"]
        assert user_model.get(conn, "other") is not None
        assert user_model.get(conn, "admin") is None
        cache = swh_cache.get(conn, "https://github.com/acme/widget")
        assert cache is not None
        assert int(cache["status"]) == swh_client.SWH_ARCHIVED


def test_create_user_script(tmp_path: Path, monkeypatch):
    from scripts import create_user

    db = tmp_path / "stars.db"
    monkeypatch.setenv("STARS_DATABASE", str(db))
    monkeypatch.setenv("STARS_DATA_DIR", str(tmp_path))
    monkeypatch.setenv("STARS_SECRET_KEY", "x")
    monkeypatch.setattr(create_user, "Config", lambda: _cfg(tmp_path, db))
    assert create_user.main(["bob", "--password", "password123"]) == 0
    assert create_user.main(["bob", "--password", "password123"]) == 1


def test_export_and_swh_scripts(tmp_path: Path, monkeypatch):
    from scripts import export_stars, swh_checker

    db = tmp_path / "stars.db"
    cfg = _cfg(tmp_path, db)
    with db_connection(db) as conn:
        source_model.create(conn, "https://example.com/z")

    monkeypatch.setattr(export_stars, "Config", lambda: cfg)
    assert export_stars.main(["-o", str(tmp_path / "out")]) == 0
    assert (tmp_path / "out" / "stars.md").is_file()
    assert (tmp_path / "out" / "stars.sql").is_file()

    class R:
        status = swh_client.SWH_ARCHIVED
        http_status = 200
        rate_remaining = 100

    monkeypatch.setattr(swh_checker, "Config", lambda: cfg)
    monkeypatch.setattr(swh_checker.swh_client, "check_origin", lambda *a, **k: R())
    assert swh_checker.main() == 0


def _cfg(tmp_path: Path, db: Path) -> Config:
    cfg = Config.__new__(Config)
    cfg.secret_key = "x"
    cfg.bind = "127.0.0.1"
    cfg.port = 48889
    cfg.data_dir = tmp_path
    cfg.database = db
    cfg.session_dir = tmp_path / "sessions"
    cfg.swh_api_token = None
    cfg.export_dir = tmp_path / "public"
    cfg.session_lifetime_seconds = 3600
    return cfg
