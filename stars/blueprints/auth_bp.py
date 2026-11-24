"""Login / logout."""

from __future__ import annotations

from flask import Blueprint, redirect, render_template, request, url_for

from stars.auth import (
    current_username,
    login_user,
    logout_user,
    require_auth,
    safe_next,
)
from stars.db import get_db
from stars.extensions import limiter
from stars.models import user as user_model

bp = Blueprint("auth", __name__)


@bp.get("/login")
def login():
    username = current_username()
    if username and user_model.get(get_db(), username):
        return redirect(url_for("sources.index"))
    return render_template(
        "login.html",
        next=request.args.get("next", "/sources"),
        error=None,
    )


@bp.post("/login")
@limiter.limit("10 per minute")
def login_post():
    username = (request.form.get("username") or "").strip()
    password = request.form.get("password") or ""
    nxt = safe_next(request.form.get("next"))
    if user_model.authenticate(get_db(), username, password):
        login_user(username)
        return redirect(nxt)
    return render_template(
        "login.html",
        next=nxt,
        error="Invalid username or password",
    ), 401


@bp.post("/logout")
@require_auth
def logout():
    logout_user()
    return redirect(url_for("auth.login"))
