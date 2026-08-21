.PHONY: install test coverage lint typecheck check docker-build docker-up

install:
	uv sync --extra dev

test:
	uv run pytest

coverage:
	uv run pytest --cov --cov-report=term-missing

lint:
	uv run ruff check .

typecheck:
	uv run mypy src

check: lint typecheck coverage

docker-build:
	docker build --tag inventory-reservation-api:local .

docker-up:
	docker compose up --build
