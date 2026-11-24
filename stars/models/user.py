"""User (single-admin) model."""

from __future__ import annotations

import sqlite3
import time

from werkzeug.security import check_password_hash, generate_password_hash


def count(conn: sqlite3.Connection) -> int:
    row = conn.execute("SELECT COUNT(*) AS c FROM users").fetchone()
    return int(row["c"])


def get(conn: sqlite3.Connection, username: str):
    return conn.execute(
        "SELECT username, password_hash, created_at FROM users WHERE username = ?",
        (username,),
    ).fetchone()


def create(conn: sqlite3.Connection, username: str, password: str) -> None:
    if count(conn) > 0:
        raise RuntimeError("user already exists")
    if len(password) < 8:
        raise ValueError("password must be at least 8 characters")
    if not username or "/" in username or len(username) > 64:
        raise ValueError("invalid username")
    conn.execute(
        "INSERT INTO users (username, password_hash, created_at) VALUES (?, ?, ?)",
        (username, generate_password_hash(password), int(time.time())),
    )
    conn.commit()


def authenticate(conn: sqlite3.Connection, username: str, password: str) -> bool:
    row = get(conn, username)
    if row is None:
        return False
    return check_password_hash(row["password_hash"], password)


def update_profile(
    conn: sqlite3.Connection,
    old_username: str,
    *,
    new_username: str | None = None,
    new_password: str | None = None,
) -> str:
    row = get(conn, old_username)
    if row is None:
        raise LookupError("user not found")
    username = old_username
    if new_username and new_username != old_username:
        if not new_username or "/" in new_username or len(new_username) > 64:
            raise ValueError("invalid username")
        if get(conn, new_username) is not None:
            raise ValueError("username taken")
        conn.execute(
            "UPDATE users SET username = ? WHERE username = ?",
            (new_username, old_username),
        )
        username = new_username
    if new_password:
        if len(new_password) < 8:
            raise ValueError("password must be at least 8 characters")
        conn.execute(
            "UPDATE users SET password_hash = ? WHERE username = ?",
            (generate_password_hash(new_password), username),
        )
    conn.commit()
    return username
