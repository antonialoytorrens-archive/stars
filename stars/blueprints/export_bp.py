"""AWESOME.md export route."""

from __future__ import annotations

from flask import Blueprint, Response

from stars.auth import require_auth
from stars.db import get_db
from stars.readme import render

bp = Blueprint("export", __name__)


@bp.get("/AWESOME.md")
@require_auth
def awesome_md():
    body = render(get_db())
    return Response(body, mimetype="text/markdown; charset=utf-8")
