#!/usr/bin/env python3
"""Write public/AWESOME.md from the current database."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from stars.config import Config  # noqa: E402
from stars.db import db_connection  # noqa: E402
from stars.readme import write_export  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("-o", "--output", help="Output path")
    args = parser.parse_args(argv)
    cfg = Config()
    cfg.ensure_dirs()
    out = Path(args.output) if args.output else cfg.export_path
    with db_connection(cfg.database) as conn:
        write_export(conn, out)
    print(f"wrote {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
