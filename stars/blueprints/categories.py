"""Category CRUD."""

from __future__ import annotations

from flask import (
    Blueprint,
    Response,
    flash,
    redirect,
    render_template,
    request,
    url_for,
)

from stars.auth import require_auth
from stars.csrf import ensure_csrf, validate_csrf
from stars.db import UNCATEGORIZED, get_db
from stars.models import category as category_model

bp = Blueprint("categories", __name__)


@bp.get("/categories.css")
@require_auth
def categories_css():
    return Response(
        category_model.css(get_db()),
        mimetype="text/css; charset=utf-8",
    )


@bp.route("/categories", methods=["GET", "POST"])
@require_auth
def index():
    conn = get_db()
    error = None
    if request.method == "POST":
        if not validate_csrf(request.form.get("csrf")):
            error = "Invalid CSRF token"
        else:
            try:
                category_model.create(
                    conn,
                    name=request.form.get("name") or "",
                    description=request.form.get("description") or "",
                    color=request.form.get("color") or "",
                )
                flash("Category created")
                return redirect(url_for("categories.index"))
            except ValueError as exc:
                error = str(exc)
    return render_template(
        "categories.html",
        csrf=ensure_csrf(),
        categories=category_model.list_all(conn),
        uncategorized=UNCATEGORIZED,
        error=error,
    )


@bp.route("/categories/<slug>", methods=["GET", "POST"])
@require_auth
def edit(slug: str):
    conn = get_db()
    cat = category_model.get(conn, slug)
    if cat is None:
        return render_template("error.html", message="Category not found"), 404
    error = None
    if request.method == "POST":
        if not validate_csrf(request.form.get("csrf")):
            error = "Invalid CSRF token"
        elif request.form.get("_method") == "delete":
            try:
                category_model.delete(conn, slug)
                flash("Category deleted")
                return redirect(url_for("categories.index"))
            except ValueError as exc:
                error = str(exc)
        else:
            try:
                category_model.update(
                    conn,
                    slug,
                    name=request.form.get("name") or "",
                    description=request.form.get("description") or "",
                    color=request.form.get("color") or "",
                )
                flash("Category updated")
                return redirect(url_for("categories.edit", slug=slug))
            except (ValueError, LookupError) as exc:
                error = str(exc)
                cat = category_model.get(conn, slug)
    return render_template(
        "category_form.html",
        csrf=ensure_csrf(),
        category=cat,
        uncategorized=UNCATEGORIZED,
        error=error,
    )
