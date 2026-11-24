"""Profile: change username / password."""

from __future__ import annotations

from flask import Blueprint, flash, redirect, render_template, request, session, url_for

from stars.auth import current_username, require_auth
from stars.csrf import ensure_csrf, validate_csrf
from stars.db import get_db
from stars.models import user as user_model

bp = Blueprint("profile", __name__)


@bp.route("/profile", methods=["GET", "POST"])
@require_auth
def profile():
    username = current_username()
    assert username
    error = None
    if request.method == "POST":
        if not validate_csrf(request.form.get("csrf")):
            error = "Invalid CSRF token"
        else:
            new_username = (request.form.get("username") or "").strip()
            new_password = request.form.get("password") or ""
            confirm = request.form.get("password_confirm") or ""
            try:
                if new_password and new_password != confirm:
                    raise ValueError("passwords do not match")
                updated = user_model.update_profile(
                    get_db(),
                    username,
                    new_username=new_username or None,
                    new_password=new_password or None,
                )
                session["user"] = updated
                flash("Profile updated")
                return redirect(url_for("profile.profile"))
            except (ValueError, LookupError) as exc:
                error = str(exc)
    return render_template(
        "profile.html",
        csrf=ensure_csrf(),
        username=current_username(),
        error=error,
    )
