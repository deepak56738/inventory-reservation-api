"""Run the service with ``python -m inventory_api``."""

import uvicorn


def main() -> None:
    uvicorn.run(
        "inventory_api.api:app",
        host="0.0.0.0",
        port=8000,
        reload=False,
    )


if __name__ == "__main__":
    main()
