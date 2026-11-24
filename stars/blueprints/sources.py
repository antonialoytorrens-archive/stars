"""Source list / CRUD / bulk."""

from __future__ import annotations

from flask import (
    Blueprint,
    current_app,
    flash,
    redirect,
    render_template,
    request,
    url_for,
)

from stars import swh_client
from stars.auth import require_auth
from stars.csrf import ensure_csrf, validate_csrf
from stars.db import UNCATEGORIZED, get_db
from stars.models import category as category_model
from stars.models import source as source_model
from stars.models import swh_cache

bp = Blueprint("sources", __name__)


def _sync_swh(conn, url: str) -> None:
    token = current_app.config.get("SWH_API_TOKEN")
    result = swh_client.check_origin(url, bearer_token=token)
    if result.status != swh_client.SWH_UNKNOWN or result.http_status in (200, 404):
        swh_cache.set_status(conn, url, result.status)


@bp.get("/")
def root():
    return redirect(url_for("sources.index"))


@bp.route("/sources", methods=["GET", "POST"])
@require_auth
def index():
    conn = get_db()
    category = request.values.get("category") or None
    q = request.values.get("q") or None
    try:
        page = int(request.values.get("page") or 1)
    except ValueError:
        page = 1
    try:
        per_page = int(request.values.get("per_page") or source_model.DEFAULT_PER_PAGE)
    except ValueError:
        per_page = source_model.DEFAULT_PER_PAGE

    if request.method == "POST":
        if not validate_csrf(request.form.get("csrf")):
            flash("Invalid CSRF token")
            return redirect(url_for("sources.index"))
        action = request.form.get("action")
        all_matching = request.form.get("all_matching") == "1"
        selected = request.form.getlist("slug")
        if all_matching:
            selected = source_model.matching_slugs(conn, category=category, q=q)
        try:
            if action == "delete":
                n = source_model.delete_many(conn, selected)
                flash(f"Deleted {n} source(s)")
            elif action == "add_category":
                cat = request.form.get("bulk_category") or ""
                n = source_model.add_category_many(conn, selected, cat)
                flash(f"Updated {n} source(s)")
            else:
                flash("Unknown action")
        except (ValueError, LookupError) as exc:
            flash(str(exc))
        return redirect(
            url_for(
                "sources.index",
                category=category or None,
                q=q or None,
                page=page,
                per_page=per_page,
            )
        )

    result = source_model.search(
        conn, category=category, q=q, page=page, per_page=per_page
    )
    for item in result["entries"]:
        item["swh_status"] = swh_cache.status_for(conn, item["original_url"])
        item["swh_label"] = swh_client.status_label(item["swh_status"])
        if item["swh_status"] == swh_client.SWH_ARCHIVED:
            item["swh_browse"] = swh_client.browse_url(item["original_url"])
        else:
            item["swh_browse"] = None

    return render_template(
        "sources.html",
        csrf=ensure_csrf(),
        result=result,
        categories=category_model.list_all(conn),
        category=category,
        q=q or "",
        per_page_options=source_model.PER_PAGE_OPTIONS,
        uncategorized=UNCATEGORIZED,
        swh_archived=swh_client.SWH_ARCHIVED,
        swh_not_found=swh_client.SWH_NOT_FOUND,
    )


@bp.route("/sources/new", methods=["GET", "POST"])
@require_auth
def new():
    conn = get_db()
    error = None
    form = {
        "original_url": "",
        "name": "",
        "description": "",
        "notes": "",
        "categories": [],
    }
    if request.method == "POST":
        form = {
            "original_url": request.form.get("original_url") or "",
            "name": request.form.get("name") or "",
            "description": request.form.get("description") or "",
            "notes": request.form.get("notes") or "",
            "categories": request.form.getlist("categories"),
        }
        if not validate_csrf(request.form.get("csrf")):
            error = "Invalid CSRF token"
        else:
            try:
                slug = source_model.create(
                    conn,
                    form["original_url"],
                    name=form["name"],
                    description=form["description"],
                    notes=form["notes"],
                    categories=form["categories"],
                )
                _sync_swh(conn, form["original_url"].strip())
                flash("Source created")
                return redirect(url_for("sources.edit", slug=slug))
            except ValueError as exc:
                error = str(exc)
    return render_template(
        "source_form.html",
        csrf=ensure_csrf(),
        source=None,
        form=form,
        categories=category_model.list_all(conn),
        uncategorized=UNCATEGORIZED,
        error=error,
    )


@bp.route("/sources/<slug>", methods=["GET", "POST"])
@require_auth
def edit(slug: str):
    conn = get_db()
    row = source_model.get(conn, slug)
    if row is None:
        return render_template("error.html", message="Source not found"), 404
    error = None
    form = {
        "original_url": row["original_url"],
        "name": row["name"],
        "description": row["description"],
        "notes": row["notes"],
        "categories": source_model.categories_for(conn, slug),
    }
    if request.method == "POST":
        if not validate_csrf(request.form.get("csrf")):
            error = "Invalid CSRF token"
        elif request.form.get("_method") == "delete":
            source_model.delete(conn, slug)
            flash("Source deleted")
            return redirect(url_for("sources.index"))
        else:
            form = {
                "original_url": request.form.get("original_url") or "",
                "name": request.form.get("name") or "",
                "description": request.form.get("description") or "",
                "notes": request.form.get("notes") or "",
                "categories": request.form.getlist("categories"),
            }
            try:
                old_url = row["original_url"]
                new_slug = source_model.update(
                    conn,
                    slug,
                    original_url=form["original_url"],
                    name=form["name"],
                    description=form["description"],
                    notes=form["notes"],
                    categories=form["categories"],
                )
                if form["original_url"].strip() != old_url:
                    _sync_swh(conn, form["original_url"].strip())
                flash("Source updated")
                return redirect(url_for("sources.edit", slug=new_slug))
            except (ValueError, LookupError) as exc:
                error = str(exc)
    status = swh_cache.status_for(conn, form["original_url"])
    return render_template(
        "source_form.html",
        csrf=ensure_csrf(),
        source=row,
        form=form,
        categories=category_model.list_all(conn),
        uncategorized=UNCATEGORIZED,
        error=error,
        swh_status=status,
        swh_label=swh_client.status_label(status),
        swh_browse=(
            swh_client.browse_url(form["original_url"])
            if status == swh_client.SWH_ARCHIVED
            else None
        ),
    )
