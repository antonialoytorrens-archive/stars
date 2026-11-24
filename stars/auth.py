"""Authentication helpers."""

from __future__ import annotations

from collections.abc import Callable
from functools import wraps
from typing import Any, TypeVar

from flask import redirect, request, session, url_for

from stars.db import get_db
from stars.models import user as user_model

F = TypeVar("F", bound=Callable[..., Any])


def current_username() -> str | None:
    return session.get("user")


def login_user(username: str) -> None:
    session.clear()
    session["user"] = username
    from stars.csrf import ensure_csrf

    ensure_csrf()


def logout_user() -> None:
    session.clear()


def require_auth(view: F) -> F:
    @wraps(view)
    def wrapped(*args: Any, **kwargs: Any):
        username = current_username()
        if not username or user_model.get(get_db(), username) is None:
            logout_user()
            nxt = request.full_path if request.query_string else request.path
            if nxt.endswith("?"):
                nxt = nxt[:-1]
            return redirect(url_for("auth.login", next=nxt))
        return view(*args, **kwargs)

    return wrapped  # type: ignore[return-value]


def safe_next(value: str | None, default: str = "/sources") -> str:
    if not value:
        return default
    if not value.startswith("/") or value.startswith("//"):
        return default
    return value
