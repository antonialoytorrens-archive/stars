"""URL / name → filesystem-safe slug (python-slugify)."""

from __future__ import annotations

import re

from slugify import slugify as _slugify

_SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9._-]{0,199}$")


def valid_slug(slug: str) -> bool:
    if not slug or slug.startswith(".") or ".." in slug:
        return False
    return bool(_SLUG_RE.match(slug))


def slugify_url(url: str) -> str:
    text = url.strip()
    for prefix in ("https://", "http://"):
        if text.lower().startswith(prefix):
            text = text[len(prefix) :]
            break
    slug = _slugify(text, max_length=200)
    if not slug or not valid_slug(slug):
        raise ValueError("could not derive slug from URL")
    return slug


def slugify_name(name: str) -> str:
    slug = _slugify(name.strip(), max_length=200)
    if not slug or not valid_slug(slug):
        raise ValueError("could not derive slug from name")
    return slug
