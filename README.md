# Stars

Personal tool for curating an awesome list of upstream projects, checked
against [Software Heritage](https://www.softwareheritage.org/).

Dependencies come from **Debian Trixie** system packages (no venv / pip).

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
| `make format` / `make lint` | ruff (optional; not in Debian archive) |
| `make swh-checker` | one SWH sweep |
| `make export` | write `public/AWESOME.md` |
| `make sonarqube` | coverage XML + pysonar (optional) |
| `make docker` | `docker compose up --build app` |
| `make docker-test` | pytest inside Compose |

## Cron

The `crontab` file refreshes Software Heritage status across newly listed software.

## License

MIT
