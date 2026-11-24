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
from stars.readme import render, write_export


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
    out = tmp_path / "AWESOME.md"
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
        write_export(conn, out)
    assert out.is_file()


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
    from scripts import export_awesome, swh_checker

    db = tmp_path / "stars.db"
    cfg = _cfg(tmp_path, db)
    with db_connection(db) as conn:
        source_model.create(conn, "https://example.com/z")

    monkeypatch.setattr(export_awesome, "Config", lambda: cfg)
    assert export_awesome.main(["-o", str(tmp_path / "out.md")]) == 0
    assert (tmp_path / "out.md").is_file()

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
    cfg.export_path = tmp_path / "AWESOME.md"
    cfg.session_lifetime_seconds = 3600
    return cfg
