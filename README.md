# Inventory Reservation API

A Dockerized FastAPI service for creating inventory items, reserving stock, and
releasing reservations safely. Reservation references are idempotent, so client
retries cannot deduct the same stock twice.

## Quick start

```bash
uv sync --extra dev
uv run uvicorn inventory_api.api:app --reload
```

Open `http://localhost:8000/docs` for the interactive API documentation.
