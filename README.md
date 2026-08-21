# Inventory Reservation API

[![CI](https://github.com/deepak56738/inventory-reservation-api/actions/workflows/ci.yml/badge.svg)](https://github.com/deepak56738/inventory-reservation-api/actions/workflows/ci.yml)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-3776AB.svg)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688.svg)](https://fastapi.tiangolo.com/)
[![Docker](https://img.shields.io/badge/docker-ready-2496ED.svg)](Dockerfile)
[![license-MIT](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)

A production-style FastAPI service for creating inventory items, reserving
stock, and releasing reservations safely.

Reservation references are idempotent: retrying the same request returns the
original reservation without deducting stock twice. Repository operations are
atomic and thread-safe, preventing concurrent requests from overselling an
item.

## Highlights

- FastAPI endpoints with generated OpenAPI and ReDoc documentation
- Explicit service, repository, domain, and HTTP schema layers
- Idempotent reservation references for safe client retries
- Atomic stock checks and updates protected by a re-entrant lock
- Structured `404`, `409`, and `422` error responses
- 40 unit and integration tests with 100% branch coverage
- Strict request validation with Pydantic
- Non-root, multi-stage Docker image with a built-in health check
- CI across Python 3.11, 3.12, and 3.13 plus a container smoke test

## API endpoints

| Method | Path | Purpose |
| --- | --- | --- |
| `GET` | `/health` | Service health and version |
| `POST` | `/v1/items` | Create an inventory item |
| `GET` | `/v1/items` | List inventory items |
| `GET` | `/v1/items/{sku}` | Fetch one item |
| `POST` | `/v1/reservations` | Reserve available stock |
| `GET` | `/v1/reservations/{id}` | Fetch one reservation |
| `POST` | `/v1/reservations/{id}/release` | Release reserved stock |

Interactive documentation is available at `/docs` while the service is
running.

## Run with Docker

```bash
docker compose up --build
```

The API will be available at `http://localhost:8000`.

Verify the health endpoint:

```bash
curl http://localhost:8000/health
```

## Run locally

```bash
uv sync --extra dev
uv run uvicorn inventory_api.api:app --reload
```

You can also run the package directly:

```bash
uv run python -m inventory_api
```

## Example workflow

Create an inventory item:

```bash
curl -X POST http://localhost:8000/v1/items \
  -H "Content-Type: application/json" \
  -d '{"sku":"HEADPHONES-BLK","name":"Black Headphones","on_hand":25}'
```

Reserve stock with a client-generated reference:

```bash
curl -X POST http://localhost:8000/v1/reservations \
  -H "Content-Type: application/json" \
  -d '{"sku":"HEADPHONES-BLK","quantity":2,"reference":"order-10042"}'
```

Sending that exact reservation request again returns the existing reservation
and leaves the reserved quantity unchanged.

## Test and quality checks

```bash
make check
```

Or run each check separately:

```bash
uv run ruff check .
uv run mypy src
uv run pytest --cov --cov-report=term-missing
```

The suite covers business logic directly and exercises the complete HTTP layer
through an in-process ASGI transport.

## Project structure

```text
inventory-reservation-api/
├── src/inventory_api/
│   ├── api.py             # FastAPI application and routes
│   ├── schemas.py         # HTTP request and response contracts
│   ├── service.py         # Validation and application operations
│   ├── repository.py      # Storage contract and atomic implementation
│   ├── domain.py          # Immutable business entities
│   └── errors.py          # Domain-specific failures
├── tests/unit/            # Service and concurrency tests
├── tests/integration/     # End-to-end HTTP behavior
├── Dockerfile             # Multi-stage non-root image
├── compose.yaml           # Local container workflow
└── .github/workflows/     # CI quality, test, and container jobs
```

See [docs/architecture.md](docs/architecture.md) for design decisions and the
storage trade-off used in this standalone service.

## License

Released under the [MIT License](LICENSE).
