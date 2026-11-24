# Stars

Personal tool for curating an awesome list of upstream projects, checked
against [Software Heritage](https://www.softwareheritage.org/).

## Quick start

```sh
python3 -m venv .venv
. .venv/bin/activate
pip install -r requirements-dev.txt
pip install -e .
cp .env.example .env   # and modify .env accordingly
python scripts/create_user.py admin
make run
```

Open `http://127.0.0.1:48889/login`.

## Make targets

| Target | Purpose |
|--------|---------|
| `make run` | uvicorn (`stars.asgi:app`) |
| `make test` / `make coverage` | pytest (+ fail under 90%) |
| `make format` / `make lint` | ruff |
| `make swh-checker` | one SWH sweep |
| `make export` | write `public/AWESOME.md` |
| `make sonarqube` | coverage XML + pysonar |
| `make deb` | build Debian package |
| `make docker-debtest` | build & install `.deb` inside Docker |

## Cron

The `crontab` file refreshes Software Heritage status across newly listed software.

## License

MIT
