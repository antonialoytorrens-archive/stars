"""Fill remaining coverage gaps."""

from __future__ import annotations

from pathlib import Path
from unittest import mock

import httpx
import pytest
from dotenv import load_dotenv
from stars import swh_client
from stars.auth import safe_next
from stars.config import Config, load_env
from stars.db import db_connection
from stars.models import category as category_model
from stars.models import source as source_model
from stars.models import user as user_model
from stars.readme import render
from stars.slugify import slugify_name, slugify_url

from tests.conftest import csrf_from


def test_safe_next():
    assert safe_next(None) == "/sources"
    assert safe_next("//evil") == "/sources"
    assert safe_next("/ok") == "/ok"


def test_dotenv(tmp_path: Path, monkeypatch):
    env = tmp_path / ".env"
    env.write_text("FOO=bar\n", encoding="utf-8")
    monkeypatch.delenv("FOO", raising=False)
    load_dotenv(env, override=True)
    assert __import__("os").environ.get("FOO") == "bar"
    monkeypatch.chdir(tmp_path)
    load_env(tmp_path)


def test_config_ensure(tmp_path: Path, monkeypatch):
    monkeypatch.setenv("STARS_SECRET_KEY", "k")
    monkeypatch.setenv("STARS_DATA_DIR", str(tmp_path / "d"))
    monkeypatch.setenv("STARS_DATABASE", str(tmp_path / "d" / "x.db"))
    monkeypatch.setattr("stars.config.load_dotenv", lambda *a, **k: False)
    cfg = Config()
    cfg.ensure_dirs()
    assert cfg.data_dir.is_dir()


def test_category_validation(tmp_path: Path):
    with db_connection(tmp_path / "c.db") as conn:
        with pytest.raises(ValueError):
            category_model.create(conn, "Bad", color="red")
        with pytest.raises(ValueError):
            category_model.create(conn, "X", slug="../no")
        category_model.create(conn, "Ok", color="#abcdef")
        with pytest.raises(ValueError):
            category_model.create(conn, "Ok")
        with pytest.raises(LookupError):
            category_model.update(conn, "missing", name="n")
        with pytest.raises(LookupError):
            category_model.delete(conn, "missing")


def test_source_errors_and_update_fields(tmp_path: Path):
    with db_connection(tmp_path / "s.db") as conn:
        category_model.create(conn, "C1", color="#000000")
        with pytest.raises(ValueError):
            source_model.create(conn, "ftp://nope")
        slug = source_model.create(conn, "https://example.com/a")
        with pytest.raises(ValueError):
            source_model.create(conn, "https://example.com/a")
        source_model.update(
            conn,
            slug,
            name="A",
            description="d",
            notes="n",
            categories=["c1"],
        )
        assert source_model.categories_for(conn, slug) == ["c1"]
        with pytest.raises(LookupError):
            source_model.update(conn, "nope", name="x")
        with pytest.raises(LookupError):
            source_model.delete(conn, "nope")
        with pytest.raises(ValueError):
            source_model.update(conn, slug, original_url="ftp://x")
        source_model.create(conn, "https://example.com/b")
        with pytest.raises(ValueError):
            source_model.update(conn, slug, original_url="https://example.com/b")
        with pytest.raises(ValueError):
            source_model.add_category_many(conn, [slug], "uncategorized")
        with pytest.raises(LookupError):
            source_model.add_category_many(conn, [slug], "missing")
        r = source_model.search(conn, per_page=7, page=0)
        assert r["per_page"] == 50
        assert r["page"] == 1


def test_user_validation(tmp_path: Path):
    with db_connection(tmp_path / "u.db") as conn:
        with pytest.raises(ValueError):
            user_model.create(conn, "u", "short")
        with pytest.raises(ValueError):
            user_model.create(conn, "", "password123")
        user_model.create(conn, "u1", "password123")
        with pytest.raises(LookupError):
            user_model.update_profile(conn, "nope")
        with pytest.raises(ValueError):
            user_model.update_profile(conn, "u1", new_username="bad/name")
        conn.execute(
            "INSERT INTO users (username, password_hash, created_at) "
            "VALUES ('u2', 'x', 1)"
        )
        conn.commit()
        with pytest.raises(ValueError):
            user_model.update_profile(conn, "u1", new_username="u2")
        with pytest.raises(ValueError):
            user_model.update_profile(conn, "u1", new_password="short")


def test_swh_bad_rate_header(monkeypatch):
    class FakeClient:
        def __init__(self, *a, **k):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def get(self, url, headers=None):
            return httpx.Response(
                200,
                headers={"x-ratelimit-remaining": "nope"},
                request=httpx.Request("GET", "http://x"),
            )

    monkeypatch.setattr(swh_client.httpx, "Client", FakeClient)
    r = swh_client.check_origin("https://x")
    assert r.status == swh_client.SWH_ARCHIVED
    assert r.rate_remaining is None


def test_readme_not_found_branch(tmp_path: Path):
    with db_connection(tmp_path / "r.db") as conn:
        source_model.create(conn, "https://example.com/z")
        from stars.models import swh_cache

        swh_cache.set_status(conn, "https://example.com/z", swh_client.SWH_NOT_FOUND)
        text = render(conn)
        assert "Not found" in text


def test_slugify_edge():
    with pytest.raises(ValueError):
        slugify_name("***")
    assert "abc" in slugify_url("HTTPS://ABC.com/X")


def test_route_error_paths(auth_client):
    auth_client.post(
        "/categories",
        data={"csrf_token": "bad", "name": "X", "description": "", "color": ""},
    )
    csrf = csrf_from(auth_client, "/categories")
    auth_client.post(
        "/categories",
        data={
            "csrf_token": csrf,
            "name": "Dup",
            "description": "",
            "color": "bad",
        },
    )
    csrf = csrf_from(auth_client, "/categories")
    auth_client.post(
        "/categories",
        data={
            "csrf_token": csrf,
            "name": "Keep",
            "description": "",
            "color": "#101010",
        },
        follow_redirects=True,
    )
    csrf = csrf_from(auth_client, "/categories/uncategorized")
    auth_client.post(
        "/categories/uncategorized",
        data={"csrf_token": csrf, "_method": "delete"},
        follow_redirects=True,
    )
    csrf = csrf_from(auth_client, "/profile")
    auth_client.post(
        "/profile",
        data={
            "csrf_token": csrf,
            "username": "admin",
            "password": "password999",
            "password_confirm": "other",
        },
    )
    csrf = csrf_from(auth_client, "/sources")
    auth_client.post(
        "/sources",
        data={
            "csrf_token": csrf,
            "action": "nope",
            "page": "1",
            "per_page": "50",
        },
        follow_redirects=True,
    )
    csrf = csrf_from(auth_client, "/sources/new")
    with mock.patch("stars.blueprints.sources.swh_client.check_origin") as check:
        check.return_value = swh_client.SwhResult(status=0, http_status=0)
        auth_client.post(
            "/sources/new",
            data={
                "csrf_token": csrf,
                "original_url": "not-a-url",
                "name": "",
                "description": "",
                "notes": "",
            },
        )


def test_swh_checker_rate_stop(tmp_path: Path, monkeypatch):
    from scripts import swh_checker

    db = tmp_path / "stars.db"
    with db_connection(db) as conn:
        source_model.create(conn, "https://example.com/1")
        source_model.create(conn, "https://example.com/2")

    class R:
        status = swh_client.SWH_ARCHIVED
        http_status = 200
        rate_remaining = 1

    cfg = Config.__new__(Config)
    cfg.secret_key = "x"
    cfg.bind = "127.0.0.1"
    cfg.port = 1
    cfg.data_dir = tmp_path
    cfg.database = db
    cfg.session_dir = tmp_path / "s"
    cfg.swh_api_token = None
    cfg.export_dir = tmp_path / "public"
    cfg.session_lifetime_seconds = 1

    monkeypatch.setattr(swh_checker, "Config", lambda: cfg)
    monkeypatch.setattr(swh_checker.swh_client, "check_origin", lambda *a, **k: R())
    assert swh_checker.run(cfg) == 0
