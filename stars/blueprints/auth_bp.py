"""Login / logout."""

from __future__ import annotations

from flask import Blueprint, redirect, render_template, request, url_for

from stars.auth import login_user, logout_user, require_auth, safe_next
from stars.csrf import ensure_csrf, validate_csrf
from stars.db import get_db
from stars.models import user as user_model

bp = Blueprint("auth", __name__)


@bp.get("/login")
def login():
    if (
        request.args.get("next") is None
        and __import__("stars.auth", fromlist=["current_username"]).current_username()
    ):
        return redirect(url_for("sources.index"))
    from stars.auth import current_username

    if current_username() and user_model.get(get_db(), current_username()):
        return redirect(url_for("sources.index"))
    return render_template(
        "login.html",
        csrf=ensure_csrf(),
        next=request.args.get("next", "/sources"),
        error=None,
    )


@bp.post("/login")
def login_post():
    if not validate_csrf(request.form.get("csrf")):
        return render_template(
            "login.html",
            csrf=ensure_csrf(),
            next=request.form.get("next", "/sources"),
            error="Invalid CSRF token",
        ), 400
    username = (request.form.get("username") or "").strip()
    password = request.form.get("password") or ""
    nxt = safe_next(request.form.get("next"))
    if user_model.authenticate(get_db(), username, password):
        login_user(username)
        return redirect(nxt)
    return render_template(
        "login.html",
        csrf=ensure_csrf(),
        next=nxt,
        error="Invalid username or password",
    ), 401


@bp.post("/logout")
@require_auth
def logout():
    logout_user()
    return redirect(url_for("auth.login"))
