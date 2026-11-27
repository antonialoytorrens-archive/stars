# Stars

Personal tool for curating an awesome list of upstream projects, checked
against [Software Heritage](https://www.softwareheritage.org/).

Environment is read from process env, then local `.env`, then
`/etc/stars/stars.conf`.

## Quick start (Docker)

```sh
cp .env.example .env   # set STARS_SECRET_KEY
docker compose up --build
```

Open `http://127.0.0.1:48889/login`.

```sh
# create admin (one-shot)
docker compose run --rm app python3 scripts/create_user.py admin

# run tests
docker compose --profile test run --rm test
# or: make docker-test
```

## Quick start (local, Debian Trixie)

```sh
sudo apt-get install -y --no-install-recommends \
  python3 python3-flask python3-flask-session python3-msgspec python3-cachelib \
  python3-flask-talisman python3-flaskext.wtf python3-flask-limiter \
  python3-dotenv python3-slugify python3-httpx python3-uvicorn \
  python3-asgiref python3-pytest python3-pytest-cov
cp .env.example .env   # and modify .env accordingly
python3 scripts/create_user.py admin
make run
```

Open `http://127.0.0.1:48889/login`.

## Make targets

| Target | Purpose |
|--------|---------|
| `make run` | uvicorn (`stars.asgi:app`) |
| `make test` / `make coverage` | pytest (+ fail under 90%) |
| `make format` / `make lint` | ruff (optional) |
| `make swh-checker` | one SWH sweep |
| `make export` | write `public/stars.md` + `public/stars.sql` |
| `make import-sql` | restore content from `public/stars.sql` (no users) |
| `make sonarqube` | coverage XML + pysonar (optional) |
| `make docker` | `docker compose up --build app` |
| `make docker-test` | pytest inside Compose |

## Export / backup (content only)

`make export` writes curated content to `public/stars.md` (human-readable) and
`public/stars.sql` (SQLite restore). Neither file includes login credentials —
the `users` table stays only in `data/stars.db` (gitignored) with `.env`.

You can commit `public/stars.md` and `public/stars.sql` as a content backup.
Restore into an initialized database:

```sh
make import-sql
# or: sqlite3 data/stars.db < public/stars.sql
python3 scripts/create_user.py admin   # only if the DB has no user yet
```

Authenticated HTTP: `GET /stars.md`, `GET /stars.sql`.

## Cron

The `crontab` file refreshes Software Heritage status across newly listed software.

## License

MIT
