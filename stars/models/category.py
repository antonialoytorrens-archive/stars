"""Category model."""

from __future__ import annotations

import re
import sqlite3

from stars.db import UNCATEGORIZED
from stars.slugify import slugify_name, valid_slug

_COLOR_RE = re.compile(r"^#[0-9a-fA-F]{6}$")


def list_all(conn: sqlite3.Connection) -> list[sqlite3.Row]:
    return list(
        conn.execute(
            """
            SELECT c.slug, c.name, c.description, c.color,
                   COUNT(sc.source_slug) AS source_count
            FROM categories c
            LEFT JOIN source_categories sc ON sc.category_slug = c.slug
            GROUP BY c.slug
            ORDER BY CASE WHEN c.slug = ? THEN 0 ELSE 1 END, c.name COLLATE NOCASE
            """,
            (UNCATEGORIZED,),
        )
    )


def get(conn: sqlite3.Connection, slug: str):
    return conn.execute(
        "SELECT slug, name, description, color FROM categories WHERE slug = ?",
        (slug,),
    ).fetchone()


def create(
    conn: sqlite3.Connection,
    name: str,
    description: str = "",
    color: str = "",
    slug: str | None = None,
) -> str:
    slug = slug or slugify_name(name)
    if not valid_slug(slug):
        raise ValueError("invalid slug")
    if get(conn, slug) is not None:
        raise ValueError("category exists")
    if color and not _COLOR_RE.match(color):
        raise ValueError("invalid color")
    conn.execute(
        "INSERT INTO categories (slug, name, description, color) VALUES (?, ?, ?, ?)",
        (slug, name.strip(), description.strip(), color.strip()),
    )
    conn.commit()
    return slug


def update(
    conn: sqlite3.Connection,
    slug: str,
    *,
    name: str,
    description: str = "",
    color: str = "",
) -> None:
    if slug == UNCATEGORIZED:
        # allow rename display fields but keep slug
        pass
    if get(conn, slug) is None:
        raise LookupError("category not found")
    if color and not _COLOR_RE.match(color):
        raise ValueError("invalid color")
    conn.execute(
        "UPDATE categories SET name = ?, description = ?, color = ? WHERE slug = ?",
        (name.strip(), description.strip(), color.strip(), slug),
    )
    conn.commit()


def delete(conn: sqlite3.Connection, slug: str) -> None:
    if slug == UNCATEGORIZED:
        raise ValueError("cannot delete uncategorized")
    if get(conn, slug) is None:
        raise LookupError("category not found")
    conn.execute("DELETE FROM source_categories WHERE category_slug = ?", (slug,))
    conn.execute("DELETE FROM categories WHERE slug = ?", (slug,))
    conn.commit()


def css(conn: sqlite3.Connection) -> str:
    lines = []
    for row in list_all(conn):
        if not row["color"]:
            continue
        lines.append(
            f".cat-{row['slug']}{{--cat-color:{row['color']};"
            f"background:color-mix(in srgb,{row['color']} 18%,transparent);"
            f"color:{row['color']};}}"
        )
    return "\n".join(lines) + ("\n" if lines else "")
