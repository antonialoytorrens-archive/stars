"""URL → filesystem-safe slug."""

from __future__ import annotations

import re
import unicodedata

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
    text = unicodedata.normalize("NFKD", text)
    text = "".join(c for c in text if not unicodedata.combining(c))
    out: list[str] = []
    dash = False
    for ch in text:
        if ch.isascii() and ch.isalnum():
            out.append(ch.lower())
            dash = False
        elif out and not dash:
            out.append("-")
            dash = True
    while out and out[-1] == "-":
        out.pop()
    slug = "".join(out)
    if not slug or not valid_slug(slug):
        raise ValueError("could not derive slug from URL")
    return slug


def slugify_name(name: str) -> str:
    text = unicodedata.normalize("NFKD", name.strip().lower())
    text = "".join(c for c in text if not unicodedata.combining(c))
    text = re.sub(r"[^a-z0-9]+", "-", text).strip("-")
    if not text or not valid_slug(text):
        raise ValueError("could not derive slug from name")
    return text
