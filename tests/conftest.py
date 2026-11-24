"""Pytest fixtures."""

from __future__ import annotations

from pathlib import Path

import pytest
from stars import create_app
from stars.config import Config
from stars.db import db_connection
from stars.models import user as user_model


@pytest.fixture()
def data_dir(tmp_path: Path) -> Path:
    d = tmp_path / "data"
    d.mkdir()
    (d / "sessions").mkdir()
    return d


@pytest.fixture()
def app(data_dir: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("STARS_SECRET_KEY", "test-secret")
    monkeypatch.setenv("STARS_DATA_DIR", str(data_dir))
    monkeypatch.setenv("STARS_DATABASE", str(data_dir / "stars.db"))
    monkeypatch.setenv("EXPORT_PATH", str(data_dir / "AWESOME.md"))
    # avoid reading real /etc or .env secrets
    monkeypatch.setattr("stars.config._load_dotenv", lambda path: None)
    cfg = Config()
    cfg.data_dir = data_dir
    cfg.database = data_dir / "stars.db"
    cfg.session_dir = data_dir / "sessions"
    cfg.export_path = data_dir / "AWESOME.md"
    cfg.secret_key = "test-secret"
    application = create_app(cfg, testing=True)
    with db_connection(cfg.database) as conn:
        user_model.create(conn, "admin", "password123")
    return application


@pytest.fixture()
def client(app):
    return app.test_client()


@pytest.fixture()
def auth_client(client):
    # login
    page = client.get("/login")
    html = page.get_data(as_text=True)
    # extract csrf from form
    import re

    m = re.search(r'name="csrf" value="([^"]+)"', html)
    assert m
    csrf = m.group(1)
    resp = client.post(
        "/login",
        data={
            "username": "admin",
            "password": "password123",
            "csrf": csrf,
            "next": "/sources",
        },
        follow_redirects=False,
    )
    assert resp.status_code in (302, 303)
    return client


def csrf_from(client, path: str) -> str:
    import re

    html = client.get(path).get_data(as_text=True)
    m = re.search(r'name="csrf" value="([^"]+)"', html)
    assert m, f"no csrf on {path}"
    return m.group(1)
