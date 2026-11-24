"""Stars — personal awesome list."""

from __future__ import annotations

from datetime import timedelta
from pathlib import Path

from cachelib.file import FileSystemCache
from flask import Flask, render_template
from flask_session import Session
from flask_talisman import Talisman

from stars.auth import current_username
from stars.config import Config
from stars.db import connect, init_schema
from stars.db import init_app as init_db
from stars.extensions import csrf, limiter


def create_app(config: Config | None = None, *, testing: bool = False) -> Flask:
    cfg = config or Config()
    if not testing:
        cfg.require_secure_secret()
    cfg.ensure_dirs()

    app = Flask(
        __name__,
        template_folder="templates",
        static_folder="static",
        static_url_path="/static",
    )
    app.config.update(
        SECRET_KEY=cfg.secret_key,
        DATABASE=str(cfg.database),
        DATA_DIR=str(cfg.data_dir),
        SWH_API_TOKEN=cfg.swh_api_token,
        EXPORT_PATH=str(cfg.export_path),
        SESSION_TYPE="cachelib",
        SESSION_CACHELIB=FileSystemCache(
            str(cfg.session_dir), threshold=500, mode=0o700
        ),
        SESSION_PERMANENT=True,
        PERMANENT_SESSION_LIFETIME=timedelta(seconds=cfg.session_lifetime_seconds),
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_NAME="stars_session",
        TESTING=testing,
        WTF_CSRF_ENABLED=True,
        WTF_CSRF_TIME_LIMIT=None,
        RATELIMIT_ENABLED=not testing,
        RATELIMIT_STORAGE_URI="memory://",
    )

    Session(app)
    init_db(app)
    csrf.init_app(app)
    limiter.init_app(app)

    Talisman(
        app,
        force_https=False,
        force_https_permanent=False,
        session_cookie_secure=False,
        content_security_policy={
            "default-src": "'self'",
            "script-src": "'none'",
            "object-src": "'none'",
            "base-uri": "'none'",
            "form-action": "'self'",
            "frame-ancestors": "'none'",
        },
        content_security_policy_nonce_in=[],
        frame_options="DENY",
        referrer_policy="same-origin",
        x_content_type_options=True,
    )

    conn = connect(Path(app.config["DATABASE"]))
    try:
        init_schema(conn)
    finally:
        conn.close()

    from stars.blueprints import auth_bp, categories, export_bp, profile, sources

    app.register_blueprint(auth_bp.bp)
    app.register_blueprint(sources.bp)
    app.register_blueprint(categories.bp)
    app.register_blueprint(profile.bp)
    app.register_blueprint(export_bp.bp)

    @app.context_processor
    def inject_nav():
        return {
            "app_name": "Stars",
            "current_user": current_username(),
        }

    @app.errorhandler(404)
    def not_found(_exc):
        return render_template("error.html", message="Not found"), 404

    return app
