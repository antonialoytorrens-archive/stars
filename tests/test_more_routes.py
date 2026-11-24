"""Extra route coverage for categories, edit, bulk delete, 404."""

from __future__ import annotations

import re
from unittest import mock

from stars import swh_client


def csrf_from(client, path: str) -> str:
    html = client.get(path).get_data(as_text=True)
    m = re.search(r'name="csrf" value="([^"]+)"', html)
    assert m
    return m.group(1)


def test_category_edit_delete_and_source_edit(auth_client):
    csrf = csrf_from(auth_client, "/categories")
    auth_client.post(
        "/categories",
        data={
            "csrf": csrf,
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
            "csrf": csrf,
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
                "csrf": csrf,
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

    # find slug from edit link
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
                "csrf": csrf,
                "original_url": "https://example.org/mod2",
                "name": "Mod2",
                "description": "d2",
                "notes": "",
                "categories": ["audio"],
            },
            follow_redirects=True,
        )

    # bulk delete all matching
    csrf = csrf_from(auth_client, "/sources")
    auth_client.post(
        "/sources",
        data={
            "csrf": csrf,
            "action": "delete",
            "all_matching": "1",
            "q": "mod",
            "category": "",
            "page": "1",
            "per_page": "50",
        },
        follow_redirects=True,
    )

    # delete category
    csrf = csrf_from(auth_client, "/categories/audio")
    auth_client.post(
        "/categories/audio",
        data={"csrf": csrf, "_method": "delete"},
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


def test_cli_help():
    from stars.cli import main

    try:
        main([])
    except SystemExit as exc:
        assert exc.code != 0
