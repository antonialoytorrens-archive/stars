"""HTTP integration tests."""

from __future__ import annotations

import re
from unittest import mock


def csrf_from(client, path: str) -> str:
    html = client.get(path).get_data(as_text=True)
    m = re.search(r'name="csrf" value="([^"]+)"', html)
    assert m, f"no csrf on {path}"
    return m.group(1)


def test_login_required(client):
    resp = client.get("/sources", follow_redirects=False)
    assert resp.status_code in (302, 303)
    assert "/login" in resp.headers["Location"]


def test_login_fail_and_ok(client):
    csrf = csrf_from(client, "/login")
    bad = client.post(
        "/login",
        data={
            "username": "admin",
            "password": "wrongwrong",
            "csrf": csrf,
            "next": "/sources",
        },
    )
    assert bad.status_code == 401
    csrf = csrf_from(client, "/login")
    ok = client.post(
        "/login",
        data={
            "username": "admin",
            "password": "password123",
            "csrf": csrf,
            "next": "/sources",
        },
        follow_redirects=False,
    )
    assert ok.status_code in (302, 303)


def test_csrf_rejected(auth_client):
    resp = auth_client.post(
        "/sources/new",
        data={
            "csrf": "bad",
            "original_url": "https://example.com/a",
            "name": "",
            "description": "",
            "notes": "",
        },
    )
    assert b"Invalid CSRF" in resp.data


def test_source_crud_and_export(auth_client):
    csrf = csrf_from(auth_client, "/sources/new")
    with mock.patch("stars.blueprints.sources.swh_client.check_origin") as check:
        from stars import swh_client

        check.return_value = swh_client.SwhResult(
            status=swh_client.SWH_ARCHIVED, http_status=200
        )
        resp = auth_client.post(
            "/sources/new",
            data={
                "csrf": csrf,
                "original_url": "https://github.com/example/proj",
                "name": "Proj",
                "description": "demo",
                "notes": "",
            },
            follow_redirects=False,
        )
        assert resp.status_code in (302, 303)

    listing = auth_client.get("/sources")
    assert b"Proj" in listing.data or b"example" in listing.data

    md = auth_client.get("/AWESOME.md")
    assert md.status_code == 200
    assert b"Awesome Mirrors" in md.data
    assert b"github.com/example/proj" in md.data

    css = auth_client.get("/categories.css")
    assert css.status_code == 200


def test_categories_and_bulk(auth_client):
    csrf = csrf_from(auth_client, "/categories")
    auth_client.post(
        "/categories",
        data={
            "csrf": csrf,
            "name": "Tools",
            "description": "t",
            "color": "#abcdef",
        },
        follow_redirects=True,
    )
    csrf = csrf_from(auth_client, "/sources/new")
    with mock.patch("stars.blueprints.sources.swh_client.check_origin") as check:
        from stars import swh_client

        check.return_value = swh_client.SwhResult(status=0, http_status=404)
        check.return_value.status = swh_client.SWH_NOT_FOUND
        for i in range(3):
            auth_client.post(
                "/sources/new",
                data={
                    "csrf": csrf_from(auth_client, "/sources/new"),
                    "original_url": f"https://example.com/p{i}",
                    "name": f"P{i}",
                    "description": "",
                    "notes": "",
                },
            )
    auth_client.get("/sources")
    # bulk add category to all matching
    csrf = csrf_from(auth_client, "/sources")
    resp = auth_client.post(
        "/sources",
        data={
            "csrf": csrf,
            "action": "add_category",
            "bulk_category": "tools",
            "all_matching": "1",
            "q": "",
            "category": "",
            "page": "1",
            "per_page": "50",
        },
        follow_redirects=True,
    )
    assert resp.status_code == 200
    assert b"tools" in resp.data or b"Tools" in resp.data


def test_profile_and_logout(auth_client):
    csrf = csrf_from(auth_client, "/profile")
    auth_client.post(
        "/profile",
        data={
            "csrf": csrf,
            "username": "admin",
            "password": "",
            "password_confirm": "",
        },
        follow_redirects=True,
    )
    csrf = csrf_from(auth_client, "/sources")
    # logout via form on any page - get sources for csrf in nav
    resp = auth_client.post(
        "/logout",
        data={"csrf": csrf},
        follow_redirects=False,
    )
    assert resp.status_code in (302, 303)
