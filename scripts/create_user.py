#!/usr/bin/env python3
"""Create the single Stars admin user."""

from __future__ import annotations

import argparse
import getpass
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from stars.config import Config  # noqa: E402
from stars.db import db_connection  # noqa: E402
from stars.models import user as user_model  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("username", nargs="?", help="Admin username")
    parser.add_argument(
        "--password",
        help="Password (prompted if omitted; min 8 chars)",
    )
    args = parser.parse_args(argv)
    username = args.username or input("Username: ").strip()
    password = args.password or getpass.getpass("Password: ")
    confirm = args.password or getpass.getpass("Confirm: ")
    if password != confirm:
        print("passwords do not match", file=sys.stderr)
        return 1
    cfg = Config()
    cfg.ensure_dirs()
    try:
        with db_connection(cfg.database) as conn:
            user_model.create(conn, username, password)
    except (RuntimeError, ValueError) as exc:
        print(str(exc), file=sys.stderr)
        return 1
    print(f"created user {username!r}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
