#!/usr/bin/env python3
"""Write public/stars.md and public/stars.sql from the current database."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from stars.config import Config  # noqa: E402
from stars.db import db_connection  # noqa: E402
from stars.readme import write_exports  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "-o",
        "--output-dir",
        help="Directory for stars.md and stars.sql (default: EXPORT_DIR)",
    )
    args = parser.parse_args(argv)
    cfg = Config()
    cfg.ensure_dirs()
    export_dir = Path(args.output_dir) if args.output_dir else cfg.export_dir
    with db_connection(cfg.database) as conn:
        md_path, sql_path = write_exports(conn, export_dir)
    print(f"wrote {md_path}")
    print(f"wrote {sql_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
