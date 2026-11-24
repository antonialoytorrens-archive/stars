"""Fill remaining coverage gaps."""

from __future__ import annotations

import re
import urllib.error
from pathlib import Path
from unittest import mock

import pytest
from stars import swh_client
from stars.auth import safe_next
from stars.config import Config, _load_dotenv, load_env
from stars.csrf import ensure_csrf, validate_csrf
from stars.db import db_connection
from stars.models import category as category_model
from stars.models import source as source_model
from stars.models import user as user_model
from stars.passwords import verify_password
from stars.readme import render
from stars.slugify import slugify_name, slugify_url


def csrf_from(client, path: str) -> str:
    html = client.get(path).get_data(as_text=True)
    m = re.search(r'name="csrf" value="([^"]+)"', html)
    assert m
    return m.group(1)


def test_safe_next_and_passwords():
    assert safe_next(None) == "/sources"
    assert safe_next("//evil") == "/sources"
    assert safe_next("/ok") == "/ok"
    assert not verify_password("x", "badformat")
    assert not verify_password("x", "argon2$a$b")


def test_dotenv(tmp_path: Path, monkeypatch):
    env = tmp_path / ".env"
    env.write_text("# c\nFOO=bar\nEMPTY=\nBADLINE\n", encoding="utf-8")
    monkeypatch.delenv("FOO", raising=False)
    _load_dotenv(env)
    assert __import__("os").environ.get("FOO") == "bar"
    _load_dotenv(tmp_path / "missing")
    monkeypatch.chdir(tmp_path)
    load_env(tmp_path)


def test_config_ensure(tmp_path: Path, monkeypatch):
    monkeypatch.setenv("STARS_SECRET_KEY", "k")
    monkeypatch.setenv("STARS_DATA_DIR", str(tmp_path / "d"))
    monkeypatch.setenv("STARS_DATABASE", str(tmp_path / "d" / "x.db"))
    monkeypatch.setattr("stars.config._load_dotenv", lambda p: None)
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
        # invalid per_page falls back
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
        user_model.create  # noqa: B018 — ensure imported
        # second user via update rename conflict
        # only one user allowed at create; update to taken name:
        # create isn't possible; simulate by direct insert then conflict
        conn.execute(
            "INSERT INTO users (username, password_hash, created_at) "
            "VALUES ('u2', 'x', 1)"
        )
        conn.commit()
        with pytest.raises(ValueError):
            user_model.update_profile(conn, "u1", new_username="u2")
        with pytest.raises(ValueError):
            user_model.update_profile(conn, "u1", new_password="short")


def test_swh_urlerror_and_bad_rate(monkeypatch):
    def boom(*a, **k):
        raise urllib.error.URLError("down")

    monkeypatch.setattr(swh_client.urllib.request, "urlopen", boom)
    assert swh_client.check_origin("https://x").status == swh_client.SWH_UNKNOWN

    class FakeResp:
        status = 200
        headers = {"x-ratelimit-remaining": "nope"}

        def read(self):
            return b""

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

    monkeypatch.setattr(
        swh_client.urllib.request, "urlopen", lambda *a, **k: FakeResp()
    )
    r = swh_client.check_origin("https://x")
    assert r.status == swh_client.SWH_ARCHIVED


def test_swh_http_non404(monkeypatch):
    def boom(*a, **k):
        raise urllib.error.HTTPError(
            "http://x", 500, "err", hdrs={"x-ratelimit-remaining": "bad"}, fp=None
        )

    monkeypatch.setattr(swh_client.urllib.request, "urlopen", boom)
    r = swh_client.check_origin("https://x")
    assert r.status == swh_client.SWH_UNKNOWN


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
    assert slugify_url("HTTPS://ABC.com/X") == "abc-com-x"


def test_csrf_validate(app):
    with app.test_request_context():
        from flask import session

        session["csrf"] = "abc"
        assert not validate_csrf(None)
        assert not validate_csrf("nope")
        assert validate_csrf("abc")
        session.pop("csrf", None)
        token = ensure_csrf()
        assert token


def test_route_error_paths(auth_client):
    # bad csrf categories
    auth_client.post(
        "/categories",
        data={"csrf": "bad", "name": "X", "description": "", "color": ""},
    )
    csrf = csrf_from(auth_client, "/categories")
    auth_client.post(
        "/categories",
        data={
            "csrf": csrf,
            "name": "Dup",
            "description": "",
            "color": "bad",
        },
    )
    csrf = csrf_from(auth_client, "/categories")
    auth_client.post(
        "/categories",
        data={
            "csrf": csrf,
            "name": "Keep",
            "description": "",
            "color": "#101010",
        },
        follow_redirects=True,
    )
    # delete uncategorized attempt via form
    csrf = csrf_from(auth_client, "/categories/uncategorized")
    auth_client.post(
        "/categories/uncategorized",
        data={"csrf": csrf, "_method": "delete"},
        follow_redirects=True,
    )
    # profile password mismatch
    csrf = csrf_from(auth_client, "/profile")
    auth_client.post(
        "/profile",
        data={
            "csrf": csrf,
            "username": "admin",
            "password": "password999",
            "password_confirm": "other",
        },
    )
    # sources bulk unknown + csrf fail
    auth_client.post(
        "/sources",
        data={"csrf": "bad", "action": "delete"},
        follow_redirects=True,
    )
    csrf = csrf_from(auth_client, "/sources")
    auth_client.post(
        "/sources",
        data={
            "csrf": csrf,
            "action": "nope",
            "page": "1",
            "per_page": "50",
        },
        follow_redirects=True,
    )
    # new source invalid url
    csrf = csrf_from(auth_client, "/sources/new")
    with mock.patch("stars.blueprints.sources.swh_client.check_origin") as check:
        check.return_value = swh_client.SwhResult(status=0, http_status=0)
        auth_client.post(
            "/sources/new",
            data={
                "csrf": csrf,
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
    cfg.export_path = tmp_path / "a.md"
    cfg.session_lifetime_seconds = 1

    monkeypatch.setattr(swh_checker, "Config", lambda: cfg)
    monkeypatch.setattr(swh_checker.swh_client, "check_origin", lambda *a, **k: R())
    assert swh_checker.run(cfg) == 0
