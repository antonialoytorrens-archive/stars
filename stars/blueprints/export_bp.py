"""stars.md / stars.sql export routes."""

from __future__ import annotations

from flask import Blueprint, Response

from stars.auth import require_auth
from stars.db import get_db
from stars.readme import render, render_sql

bp = Blueprint("export", __name__)


@bp.get("/stars.md")
@require_auth
def stars_md():
    body = render(get_db())
    return Response(body, mimetype="text/markdown; charset=utf-8")


@bp.get("/stars.sql")
@require_auth
def stars_sql():
    body = render_sql(get_db())
    return Response(body, mimetype="application/sql; charset=utf-8")
