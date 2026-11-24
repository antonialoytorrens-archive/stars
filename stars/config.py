"""Application configuration from environment."""

from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

INSECURE_SECRET_KEYS = frozenset(
    {
        "",
        "dev-insecure-key",
        "change-me",
        "please-change-me",
        "test-secret",
        "replace-with-a-long-random-secret",
        "x",
    }
)


def load_env(root: Path | None = None) -> None:
    root = root or Path.cwd()
    load_dotenv(root / ".env", override=False)
    conf = Path("/etc/stars/stars.conf")
    if conf.is_file():
        # shell-style KEY=VAL; dotenv accepts the same for simple files
        load_dotenv(conf, override=False)


class Config:
    def __init__(self) -> None:
        load_env()
        self.secret_key = os.environ.get("STARS_SECRET_KEY") or "dev-insecure-key"
        self.bind = os.environ.get("STARS_BIND", "127.0.0.1")
        self.port = int(os.environ.get("STARS_PORT", "48889"))
        self.data_dir = Path(os.environ.get("STARS_DATA_DIR", "data")).resolve()
        self.database = Path(
            os.environ.get("STARS_DATABASE", str(self.data_dir / "stars.db"))
        ).resolve()
        self.session_dir = self.data_dir / "sessions"
        self.swh_api_token = os.environ.get("SWH_API_TOKEN", "") or None
        self.export_path = Path(
            os.environ.get("EXPORT_PATH", "public/AWESOME.md")
        ).resolve()
        self.session_lifetime_seconds = int(
            os.environ.get("STARS_SESSION_TTL", str(60 * 60))
        )

    def ensure_dirs(self) -> None:
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.session_dir.mkdir(parents=True, exist_ok=True)
        self.export_path.parent.mkdir(parents=True, exist_ok=True)

    def require_secure_secret(self) -> None:
        if self.secret_key in INSECURE_SECRET_KEYS:
            raise RuntimeError(
                "STARS_SECRET_KEY is missing or insecure; set a strong secret"
            )
