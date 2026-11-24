"""Unit tests for helpers."""

from __future__ import annotations

import pytest
from stars.backoff import interval, is_due
from stars.passwords import hash_password, verify_password
from stars.slugify import slugify_name, slugify_url, valid_slug


def test_slugify_url():
    assert slugify_url("https://github.com/Foo/Bar") == "github-com-foo-bar"
    assert slugify_url("http://Example.ORG/a_b") == "example-org-a-b"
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


def test_passwords():
    h = hash_password("password123")
    assert verify_password("password123", h)
    assert not verify_password("wrong", h)
    assert not verify_password("x", "bad")
