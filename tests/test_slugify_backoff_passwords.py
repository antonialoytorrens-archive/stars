"""Unit tests for helpers."""

from __future__ import annotations

import pytest
from stars.backoff import interval, is_due
from stars.slugify import slugify_name, slugify_url, valid_slug
from werkzeug.security import check_password_hash, generate_password_hash


def test_slugify_url():
    assert slugify_url("https://github.com/Foo/Bar") == "github-com-foo-bar"
    assert "example" in slugify_url("http://Example.ORG/a_b")
    with pytest.raises(ValueError):
        slugify_url("https://")


def test_slugify_name_and_valid():
    assert slugify_name("Hello World") == "hello-world"
    assert valid_slug("abc-1")
    assert not valid_slug("../x")
    assert not valid_slug(".hidden")


def test_backoff():
    assert interval(0) == 24 * 60 * 60
    assert interval(1) == 48 * 60 * 60
    assert interval(100) == 90 * 24 * 60 * 60
    assert is_due(0, 0, 1)
    assert not is_due(100, 0, 100)


def test_passwords_werkzeug():
    h = generate_password_hash("password123")
    assert check_password_hash(h, "password123")
    assert not check_password_hash(h, "wrong")
