"""Extra route coverage for categories, edit, bulk delete, 404."""

from __future__ import annotations

import re
from unittest import mock

import pytest
from stars import create_app, swh_client
from stars.config import Config

from tests.conftest import csrf_from


def test_category_edit_delete_and_source_edit(auth_client):
    csrf = csrf_from(auth_client, "/categories")
    auth_client.post(
        "/categories",
        data={
            "csrf_token": csrf,
            "name": "Audio",
            "description": "sound",
            "color": "#112233",
        },
        follow_redirects=True,
    )
    csrf = csrf_from(auth_client, "/categories/audio")
    auth_client.post(
        "/categories/audio",
        data={
            "csrf_token": csrf,
            "name": "Audio libs",
            "description": "sound",
            "color": "#445566",
        },
        follow_redirects=True,
    )
    page = auth_client.get("/categories/audio")
    assert b"Audio libs" in page.data

    with mock.patch("stars.blueprints.sources.swh_client.check_origin") as check:
        check.return_value = swh_client.SwhResult(
            status=swh_client.SWH_UNKNOWN, http_status=500
        )
        csrf = csrf_from(auth_client, "/sources/new")
        auth_client.post(
            "/sources/new",
            data={
                "csrf_token": csrf,
                "original_url": "https://example.org/mod",
                "name": "Mod",
                "description": "d",
                "notes": "n",
                "categories": ["audio"],
            },
            follow_redirects=True,
        )

    listing = auth_client.get("/sources")
    assert b"example.org/mod" in listing.data

    m = re.search(rb'href="/sources/([^"]+)"', listing.data)
    assert m
    slug = m.group(1).decode()
    csrf = csrf_from(auth_client, f"/sources/{slug}")
    with mock.patch("stars.blueprints.sources.swh_client.check_origin") as check:
        check.return_value = swh_client.SwhResult(
            status=swh_client.SWH_ARCHIVED, http_status=200
        )
        auth_client.post(
            f"/sources/{slug}",
            data={
                "csrf_token": csrf,
                "original_url": "https://example.org/mod2",
                "name": "Mod2",
                "description": "d2",
                "notes": "",
                "categories": ["audio"],
            },
            follow_redirects=True,
        )

    csrf = csrf_from(auth_client, "/sources")
    auth_client.post(
        "/sources",
        data={
            "csrf_token": csrf,
            "action": "delete",
            "all_matching": "1",
            "q": "mod",
            "category": "",
            "page": "1",
            "per_page": "50",
        },
        follow_redirects=True,
    )

    csrf = csrf_from(auth_client, "/categories/audio")
    auth_client.post(
        "/categories/audio",
        data={"csrf_token": csrf, "_method": "delete"},
        follow_redirects=True,
    )
    assert auth_client.get("/categories/audio").status_code == 404
    assert auth_client.get("/nope").status_code == 404


def test_root_redirect(auth_client):
    resp = auth_client.get("/", follow_redirects=False)
    assert resp.status_code in (302, 303)
    assert "/sources" in resp.headers["Location"]


def test_logged_in_login_redirect(auth_client):
    resp = auth_client.get("/login", follow_redirects=False)
    assert resp.status_code in (302, 303)


def test_asgi_import():
    from stars.asgi import app

    assert app is not None


def test_cli_defaults_to_serve():
    from stars.cli import main

    with mock.patch("uvicorn.run") as run:
        assert main([]) == 0
        run.assert_called_once()
        kwargs = run.call_args.kwargs
        assert kwargs["workers"] == 1
        assert "stars.asgi:app" in run.call_args.args


def test_insecure_secret_rejected(tmp_path, monkeypatch):
    monkeypatch.setenv("STARS_SECRET_KEY", "dev-insecure-key")
    monkeypatch.setenv("STARS_DATA_DIR", str(tmp_path))
    monkeypatch.setenv("STARS_DATABASE", str(tmp_path / "x.db"))
    monkeypatch.setattr("stars.config.load_dotenv", lambda *a, **k: False)
    cfg = Config()
    cfg.data_dir = tmp_path
    cfg.database = tmp_path / "x.db"
    cfg.session_dir = tmp_path / "sessions"
    cfg.export_path = tmp_path / "out.md"
    cfg.secret_key = "dev-insecure-key"
    with pytest.raises(RuntimeError):
        create_app(cfg, testing=False)
