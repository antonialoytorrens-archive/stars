"""stars.md / stars.sql export renderers."""

from __future__ import annotations

import sqlite3
from datetime import UTC, datetime
from pathlib import Path

from stars import swh_client
from stars.db import UNCATEGORIZED
from stars.models import category as category_model
from stars.models import source as source_model
from stars.models import swh_cache


def _fmt_date(ts: int) -> str:
    if not ts:
        return "unknown"
    return datetime.fromtimestamp(ts, tz=UTC).strftime("%Y-%m-%d")


def render(conn: sqlite3.Connection) -> str:
    """Render curated list as Markdown (stars.md)."""
    lines: list[str] = [
        "# Awesome Mirrors",
        "",
        f"_Generated {datetime.now(tz=UTC).strftime('%Y-%m-%d %H:%M UTC')}_",
        "",
    ]
    cats = category_model.list_all(conn)
    sources = source_model.list_all(conn)
    by_cat: dict[str, list[sqlite3.Row]] = {c["slug"]: [] for c in cats}
    uncategorized: list[sqlite3.Row] = []
    for s in sources:
        assigned = source_model.categories_for(conn, s["slug"])
        if not assigned:
            uncategorized.append(s)
        else:
            for slug in assigned:
                by_cat.setdefault(slug, []).append(s)

    def emit_section(title: str, items: list[sqlite3.Row]) -> None:
        if not items:
            return
        lines.append(f"## {title}")
        lines.append("")
        for s in sorted(items, key=lambda r: r["original_url"].lower()):
            name = source_model.display_name(s)
            lines.append(
                f"- **[{name}]({s['original_url']})**",
            )
            if s["description"]:
                lines[-1] += f" — {s['description']}"
            cache = swh_cache.get(conn, s["original_url"])
            status = int(cache["status"]) if cache else swh_client.SWH_UNKNOWN
            checked_at = int(cache["checked_at"]) if cache else 0
            if status == swh_client.SWH_ARCHIVED:
                lines.append(
                    f"  ✅ [Archived in Software Heritage]"
                    f"({swh_client.browse_url(s['original_url'])})"
                )
            elif status == swh_client.SWH_NOT_FOUND:
                lines.append(
                    f"  ⚠️ Not found in Software Heritage as of {_fmt_date(checked_at)}"
                )
            else:
                lines.append("  ❔ Not checked yet")
            lines.append("")

    emit_section("Uncategorized", uncategorized)
    for c in cats:
        if c["slug"] == UNCATEGORIZED:
            continue
        emit_section(c["name"], by_cat.get(c["slug"], []))

    lines.append(f"_Sources: {len(sources)}_")
    lines.append("")
    return "\n".join(lines)


def _sql_literal(value: object) -> str:
    if value is None:
        return "NULL"
    if isinstance(value, bool):
        return "1" if value else "0"
    if isinstance(value, int):
        return str(value)
    if isinstance(value, float):
        return str(int(value)) if value.is_integer() else repr(value)
    text = str(value).replace("'", "''")
    return f"'{text}'"


def _sql_insert(table: str, columns: tuple[str, ...], row: sqlite3.Row) -> str:
    vals = ", ".join(_sql_literal(row[c]) for c in columns)
    cols = ", ".join(columns)
    return f"INSERT INTO {table} ({cols}) VALUES ({vals});"


def render_sql(conn: sqlite3.Connection) -> str:
    """Dump content tables as SQLite SQL (never includes users)."""
    generated = datetime.now(tz=UTC).strftime("%Y-%m-%d %H:%M UTC")
    lines: list[str] = [
        "-- stars content export (no users)",
        f"-- Generated {generated}",
        "PRAGMA foreign_keys = OFF;",
        "BEGIN;",
        "DELETE FROM source_categories;",
        "DELETE FROM swh_cache;",
        "DELETE FROM sources;",
        "DELETE FROM categories;",
    ]

    cat_cols = ("slug", "name", "description", "color")
    for row in conn.execute(
        "SELECT slug, name, description, color FROM categories ORDER BY slug"
    ):
        lines.append(_sql_insert("categories", cat_cols, row))

    src_cols = (
        "slug",
        "name",
        "original_url",
        "description",
        "notes",
        "created_at",
        "updated_at",
    )
    for row in conn.execute(
        """
        SELECT slug, name, original_url, description, notes, created_at, updated_at
        FROM sources ORDER BY slug
        """
    ):
        lines.append(_sql_insert("sources", src_cols, row))

    sc_cols = ("source_slug", "category_slug")
    for row in conn.execute(
        """
        SELECT source_slug, category_slug FROM source_categories
        ORDER BY source_slug, category_slug
        """
    ):
        lines.append(_sql_insert("source_categories", sc_cols, row))

    cache_cols = ("original_url", "status", "checked_at", "check_count")
    for row in conn.execute(
        """
        SELECT original_url, status, checked_at, check_count
        FROM swh_cache ORDER BY original_url
        """
    ):
        lines.append(_sql_insert("swh_cache", cache_cols, row))

    lines.extend(["COMMIT;", "PRAGMA foreign_keys = ON;", ""])
    return "\n".join(lines)


def write_exports(conn: sqlite3.Connection, export_dir) -> tuple[Path, Path]:
    """Write stars.md and stars.sql under export_dir."""
    export_dir = Path(export_dir)
    export_dir.mkdir(parents=True, exist_ok=True)
    md_path = export_dir / "stars.md"
    sql_path = export_dir / "stars.sql"
    md_path.write_text(render(conn), encoding="utf-8")
    sql_path.write_text(render_sql(conn), encoding="utf-8")
    return md_path, sql_path
