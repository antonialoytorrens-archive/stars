"""AWESOME.md renderer."""

from __future__ import annotations

import sqlite3
from datetime import UTC, datetime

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


def write_export(conn: sqlite3.Connection, path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(render(conn), encoding="utf-8")
