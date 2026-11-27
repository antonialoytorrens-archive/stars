PYTHON ?= python3
HOST ?= 127.0.0.1
PORT ?= 48889
STARS_DATABASE ?= data/stars.db
EXPORT_DIR ?= public
SRC = stars scripts tests
export PYTHONPATH := $(CURDIR)$(if $(PYTHONPATH),:$(PYTHONPATH))

ifneq (,$(wildcard .env))
include .env
export
endif

.PHONY: help format lint test coverage run create-user swh-checker export \
	import-sql sonarqube clean docker docker-test perf check

help:
	@echo "Stars make targets:"
	@echo "  format / lint   ruff (optional; not in Debian archive)"
	@echo "  test / coverage pytest (+ cov fail-under 90)"
	@echo "  perf            performance sanity test"
	@echo "  run             uvicorn on $(HOST):$(PORT)"
	@echo "  create-user / swh-checker / export / import-sql"
	@echo "  sonarqube       coverage xml + pysonar (optional)"
	@echo "  docker          docker compose up --build app"
	@echo "  docker-test     docker compose --profile test run --rm test"
	@echo "  check           format-check + lint + coverage + perf"

format:
	ruff check --fix $(SRC)
	ruff format $(SRC)

lint:
	ruff check $(SRC)
	ruff format --check $(SRC)

test:
	$(PYTHON) -m pytest

coverage:
	mkdir -p reports
	$(PYTHON) -m pytest --cov=stars --cov=scripts --cov-report=term-missing \
		--cov-report=xml:reports/coverage.xml --cov-fail-under=90

perf:
	$(PYTHON) -m pytest tests/test_perf.py -v

run:
	$(PYTHON) -m uvicorn stars.asgi:app --host $(HOST) --port $(PORT) --workers 1

create-user:
	$(PYTHON) scripts/create_user.py

swh-checker:
	$(PYTHON) scripts/swh_checker.py

export:
	$(PYTHON) scripts/export_stars.py

import-sql:
	sqlite3 "$(STARS_DATABASE)" < "$(EXPORT_DIR)/stars.sql"

sonarqube: coverage
	pysonar \
		--sonar-host-url=$(SONAR_HOST_URL) \
		--sonar-token=$(SONAR_TOKEN) \
		--sonar-project-key=$(SONAR_PROJECT_KEY)

check: lint coverage perf

clean:
	find . -type d -name __pycache__ -exec rm -rf {} +
	rm -rf .coverage .ruff_cache .pytest_cache *.egg-info dist build
	rm -f reports/coverage.xml

docker:
	docker compose up --build app

docker-test:
	docker compose build app
	docker compose --profile test run --rm test
