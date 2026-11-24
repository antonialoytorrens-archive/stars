"""Source (curated URL) model."""

from __future__ import annotations

import sqlite3
import time
from typing import Any

from stars.db import UNCATEGORIZED
from stars.slugify import slugify_url, valid_slug

PER_PAGE_OPTIONS = (10, 20, 30, 50, 100, 200)
DEFAULT_PER_PAGE = 50


def display_name(row: sqlite3.Row | dict[str, Any]) -> str:
    name = (row["name"] or "").strip()
    if name:
        return name
    url = row["original_url"]
    return url.rstrip("/").rsplit("/", 1)[-1] or url


def categories_for(conn: sqlite3.Connection, slug: str) -> list[str]:
    rows = conn.execute(
        """
        SELECT category_slug FROM source_categories
        WHERE source_slug = ? ORDER BY category_slug
        """,
        (slug,),
    ).fetchall()
    return [r["category_slug"] for r in rows]


def get(conn: sqlite3.Connection, slug: str):
    row = conn.execute(
        """
        SELECT slug, name, original_url, description, notes, created_at, updated_at
        FROM sources WHERE slug = ?
        """,
        (slug,),
    ).fetchone()
    return row


def get_by_url(conn: sqlite3.Connection, url: str):
    return conn.execute(
        "SELECT slug FROM sources WHERE original_url = ?",
        (url,),
    ).fetchone()


def _set_categories(
    conn: sqlite3.Connection, slug: str, category_slugs: list[str]
) -> None:
    conn.execute("DELETE FROM source_categories WHERE source_slug = ?", (slug,))
    cleaned = [c for c in category_slugs if c and c != UNCATEGORIZED and valid_slug(c)]
    # dedupe preserve order
    seen: set[str] = set()
    for cat in cleaned:
        if cat in seen:
            continue
        seen.add(cat)
        exists = conn.execute(
            "SELECT 1 FROM categories WHERE slug = ?", (cat,)
        ).fetchone()
        if exists:
            conn.execute(
                """
                INSERT INTO source_categories (source_slug, category_slug)
                VALUES (?, ?)
                """,
                (slug, cat),
            )


def create(
    conn: sqlite3.Connection,
    original_url: str,
    *,
    name: str = "",
    description: str = "",
    notes: str = "",
    categories: list[str] | None = None,
) -> str:
    url = original_url.strip()
    if not url.startswith(("http://", "https://")):
        raise ValueError("URL must start with http:// or https://")
    slug = slugify_url(url)
    if get(conn, slug) is not None or get_by_url(conn, url) is not None:
        raise ValueError("source already exists")
    now = int(time.time())
    conn.execute(
        """
        INSERT INTO sources
        (slug, name, original_url, description, notes, created_at, updated_at)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (slug, name.strip(), url, description.strip(), notes.strip(), now, now),
    )
    _set_categories(conn, slug, categories or [])
    conn.commit()
    return slug


def update(
    conn: sqlite3.Connection,
    slug: str,
    *,
    original_url: str | None = None,
    name: str | None = None,
    description: str | None = None,
    notes: str | None = None,
    categories: list[str] | None = None,
) -> str:
    row = get(conn, slug)
    if row is None:
        raise LookupError("source not found")
    url = row["original_url"]
    new_slug = slug
    if original_url is not None and original_url.strip() != url:
        url = original_url.strip()
        if not url.startswith(("http://", "https://")):
            raise ValueError("URL must start with http:// or https://")
        new_slug = slugify_url(url)
        if new_slug != slug and get(conn, new_slug) is not None:
            raise ValueError("source already exists")
        other = get_by_url(conn, url)
        if other is not None and other["slug"] != slug:
            raise ValueError("source already exists")
        # rewrite PK: recreate row
        cats = categories if categories is not None else categories_for(conn, slug)
        conn.execute("DELETE FROM source_categories WHERE source_slug = ?", (slug,))
        conn.execute("DELETE FROM sources WHERE slug = ?", (slug,))
        now = int(time.time())
        conn.execute(
            """
            INSERT INTO sources
            (slug, name, original_url, description, notes, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                new_slug,
                (name if name is not None else row["name"]).strip(),
                url,
                (
                    description if description is not None else row["description"]
                ).strip(),
                (notes if notes is not None else row["notes"]).strip(),
                row["created_at"],
                now,
            ),
        )
        _set_categories(conn, new_slug, cats)
        conn.commit()
        return new_slug

    fields = {
        "name": name if name is not None else row["name"],
        "description": description if description is not None else row["description"],
        "notes": notes if notes is not None else row["notes"],
    }
    conn.execute(
        """
        UPDATE sources
        SET name = ?, description = ?, notes = ?, updated_at = ?
        WHERE slug = ?
        """,
        (
            fields["name"].strip(),
            fields["description"].strip(),
            fields["notes"].strip(),
            int(time.time()),
            slug,
        ),
    )
    if categories is not None:
        _set_categories(conn, slug, categories)
    conn.commit()
    return slug


def delete(conn: sqlite3.Connection, slug: str) -> None:
    if get(conn, slug) is None:
        raise LookupError("source not found")
    conn.execute("DELETE FROM source_categories WHERE source_slug = ?", (slug,))
    conn.execute("DELETE FROM sources WHERE slug = ?", (slug,))
    conn.commit()


def delete_many(conn: sqlite3.Connection, slugs: list[str]) -> int:
    n = 0
    for slug in slugs:
        if get(conn, slug) is not None:
            conn.execute("DELETE FROM source_categories WHERE source_slug = ?", (slug,))
            conn.execute("DELETE FROM sources WHERE slug = ?", (slug,))
            n += 1
    conn.commit()
    return n


def add_category_many(
    conn: sqlite3.Connection, slugs: list[str], category_slug: str
) -> int:
    if category_slug == UNCATEGORIZED or not valid_slug(category_slug):
        raise ValueError("invalid category")
    if (
        conn.execute(
            "SELECT 1 FROM categories WHERE slug = ?", (category_slug,)
        ).fetchone()
        is None
    ):
        raise LookupError("category not found")
    n = 0
    for slug in slugs:
        if get(conn, slug) is None:
            continue
        conn.execute(
            """
            INSERT OR IGNORE INTO source_categories (source_slug, category_slug)
            VALUES (?, ?)
            """,
            (slug, category_slug),
        )
        n += 1
    conn.commit()
    return n


def _filter_sql(category: str | None, q: str | None) -> tuple[str, list[Any]]:
    where: list[str] = []
    params: list[Any] = []
    if category == UNCATEGORIZED:
        where.append(
            """NOT EXISTS (
                SELECT 1 FROM source_categories sc0
                WHERE sc0.source_slug = s.slug
            )"""
        )
    elif category:
        where.append(
            """EXISTS (
                SELECT 1 FROM source_categories sc0
                WHERE sc0.source_slug = s.slug AND sc0.category_slug = ?
            )"""
        )
        params.append(category)
    if q:
        where.append(
            "("
            "s.original_url LIKE ? OR s.name LIKE ? OR "
            "s.description LIKE ? OR s.notes LIKE ?"
            ")"
        )
        like = f"%{q}%"
        params.extend([like, like, like, like])
    clause = (" WHERE " + " AND ".join(where)) if where else ""
    return clause, params


def search(
    conn: sqlite3.Connection,
    *,
    category: str | None = None,
    q: str | None = None,
    page: int = 1,
    per_page: int = DEFAULT_PER_PAGE,
) -> dict[str, Any]:
    if per_page not in PER_PAGE_OPTIONS:
        per_page = DEFAULT_PER_PAGE
    page = max(1, page)
    clause, params = _filter_sql(category, q.strip() if q else None)
    total = conn.execute(
        f"SELECT COUNT(*) AS c FROM sources s{clause}", params
    ).fetchone()["c"]
    offset = (page - 1) * per_page
    rows = conn.execute(
        f"""
        SELECT s.slug, s.name, s.original_url, s.description, s.notes,
               s.created_at, s.updated_at
        FROM sources s
        {clause}
        ORDER BY s.original_url COLLATE NOCASE
        LIMIT ? OFFSET ?
        """,
        [*params, per_page, offset],
    ).fetchall()
    items = []
    for row in rows:
        d = dict(row)
        d["categories"] = categories_for(conn, row["slug"])
        d["display_name"] = display_name(row)
        items.append(d)
    pages = max(1, (int(total) + per_page - 1) // per_page)
    return {
        "entries": items,
        "total": int(total),
        "page": page,
        "per_page": per_page,
        "pages": pages,
    }


def matching_slugs(
    conn: sqlite3.Connection, *, category: str | None = None, q: str | None = None
) -> list[str]:
    clause, params = _filter_sql(category, q.strip() if q else None)
    rows = conn.execute(
        f"SELECT s.slug FROM sources s{clause} ORDER BY s.slug", params
    ).fetchall()
    return [r["slug"] for r in rows]


def list_all(conn: sqlite3.Connection) -> list[sqlite3.Row]:
    return list(
        conn.execute(
            """
            SELECT slug, name, original_url, description, notes, created_at, updated_at
            FROM sources ORDER BY original_url COLLATE NOCASE
            """
        )
    )
