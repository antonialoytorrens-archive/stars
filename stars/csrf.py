"""CSRF tokens stored in the session."""

from __future__ import annotations

import secrets

from flask import session


def ensure_csrf() -> str:
    token = session.get("csrf")
    if not token:
        token = secrets.token_hex(32)
        session["csrf"] = token
    return token


def validate_csrf(token: str | None) -> bool:
    expected = session.get("csrf")
    if not expected or not token:
        return False
    return secrets.compare_digest(expected, token)
