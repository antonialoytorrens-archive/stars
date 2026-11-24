PYTHON ?= python3
HOST ?= 127.0.0.1
PORT ?= 48889
SRC = stars scripts tests

ifneq (,$(wildcard .env))
include .env
export
endif

.PHONY: help install format lint test coverage run create-user swh-checker export \
	sonarqube clean deb docker-debtest perf check

help:
	@echo "Stars make targets:"
	@echo "  install         pip install -e . and requirements-dev"
	@echo "  format / lint   ruff"
	@echo "  test / coverage pytest (+ cov fail-under 90)"
	@echo "  perf            performance sanity test"
	@echo "  run             uvicorn on $(HOST):$(PORT)"
	@echo "  create-user / swh-checker / export"
	@echo "  sonarqube       coverage xml + pysonar"
	@echo "  deb             dpkg-buildpackage"
	@echo "  docker-debtest  build and install .deb in Docker"
	@echo "  check           format-check + lint + coverage + perf"

install:
	$(PYTHON) -m pip install -r requirements-dev.txt
	$(PYTHON) -m pip install -e .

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
	uvicorn stars.asgi:app --host $(HOST) --port $(PORT) --workers 1

create-user:
	$(PYTHON) scripts/create_user.py

swh-checker:
	$(PYTHON) scripts/swh_checker.py

export:
	$(PYTHON) scripts/export_awesome.py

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

deb:
	dpkg-buildpackage -us -uc -b

docker-debtest:
	docker build -f Dockerfile.debtest -t stars-debtest .
	docker run --rm stars-debtest
