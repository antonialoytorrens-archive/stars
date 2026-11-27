"""CLI entry: stars [serve] — create-user helpers via scripts preferred."""

from __future__ import annotations

import argparse
import sys


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    # Service binary `/usr/bin/stars` runs with no args → serve.
    if not argv or argv[0].startswith("-"):
        argv = ["serve", *argv]

    parser = argparse.ArgumentParser(prog="stars")
    sub = parser.add_subparsers(dest="cmd", required=True)

    serve = sub.add_parser("serve", help="Run uvicorn")
    serve.add_argument("--host", default=None)
    serve.add_argument("--port", type=int, default=None)

    args = parser.parse_args(argv)
    if args.cmd == "serve":
        from stars.config import Config

        cfg = Config()
        host = args.host or cfg.bind
        port = args.port or cfg.port
        import uvicorn

        uvicorn.run("stars.asgi:app", host=host, port=port, workers=1)
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
