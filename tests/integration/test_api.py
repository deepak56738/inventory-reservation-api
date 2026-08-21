from collections.abc import AsyncIterator

import httpx
import pytest

from inventory_api.api import create_app

pytestmark = pytest.mark.anyio


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


@pytest.fixture
async def client() -> AsyncIterator[httpx.AsyncClient]:
    transport = httpx.ASGITransport(app=create_app())
    async with httpx.AsyncClient(
        transport=transport,
        base_url="http://testserver",
    ) as test_client:
        yield test_client


async def create_item(
    client: httpx.AsyncClient,
    *,
    sku: str = "SKU-1",
    on_hand: int = 10,
) -> httpx.Response:
    return await client.post(
        "/v1/items",
        json={"sku": sku, "name": "Demo Item", "on_hand": on_hand},
    )


async def test_health_endpoint(client: httpx.AsyncClient) -> None:
    response = await client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "version": "1.0.0"}


async def test_item_lifecycle(client: httpx.AsyncClient) -> None:
    created = await create_item(client, sku=" widget-1 ", on_hand=12)
    fetched = await client.get("/v1/items/widget-1")
    listed = await client.get("/v1/items")

    expected = {
        "sku": "WIDGET-1",
        "name": "Demo Item",
        "on_hand": 12,
        "reserved": 0,
        "available": 12,
    }
    assert created.status_code == 201
    assert created.json() == expected
    assert fetched.status_code == 200
    assert fetched.json() == expected
    assert listed.json() == [expected]


async def test_duplicate_item_returns_structured_conflict(
    client: httpx.AsyncClient,
) -> None:
    await create_item(client)

    response = await create_item(client)

    assert response.status_code == 409
    assert response.json() == {
        "error": {
            "code": "item_already_exists",
            "message": "item 'SKU-1' already exists",
        }
    }


async def test_missing_item_returns_structured_not_found(
    client: httpx.AsyncClient,
) -> None:
    response = await client.get("/v1/items/missing")

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "item_not_found"


async def test_reservation_and_release_workflow(
    client: httpx.AsyncClient,
) -> None:
    await create_item(client, on_hand=10)
    created = await client.post(
        "/v1/reservations",
        json={"sku": "SKU-1", "quantity": 4, "reference": "order-1001"},
    )
    reservation = created.json()
    fetched = await client.get(f"/v1/reservations/{reservation['id']}")
    item_while_reserved = await client.get("/v1/items/SKU-1")
    released = await client.post(
        f"/v1/reservations/{reservation['id']}/release"
    )
    item_after_release = await client.get("/v1/items/SKU-1")

    assert created.status_code == 201
    assert reservation["status"] == "active"
    assert reservation["released_at"] is None
    assert fetched.json() == reservation
    assert item_while_reserved.json()["available"] == 6
    assert released.status_code == 200
    assert released.json()["status"] == "released"
    assert released.json()["released_at"] is not None
    assert item_after_release.json()["available"] == 10


async def test_reservation_retry_returns_same_resource(
    client: httpx.AsyncClient,
) -> None:
    await create_item(client)
    payload = {"sku": "SKU-1", "quantity": 3, "reference": "order-1"}

    first = await client.post("/v1/reservations", json=payload)
    retry = await client.post("/v1/reservations", json=payload)

    assert retry.status_code == 201
    assert retry.json() == first.json()
    item = await client.get("/v1/items/SKU-1")
    assert item.json()["reserved"] == 3


async def test_insufficient_stock_returns_conflict(
    client: httpx.AsyncClient,
) -> None:
    await create_item(client, on_hand=2)

    response = await client.post(
        "/v1/reservations",
        json={"sku": "SKU-1", "quantity": 3, "reference": "order-1"},
    )

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "insufficient_stock"


async def test_reference_conflict_returns_409(client: httpx.AsyncClient) -> None:
    await create_item(client)
    await client.post(
        "/v1/reservations",
        json={"sku": "SKU-1", "quantity": 2, "reference": "order-1"},
    )

    response = await client.post(
        "/v1/reservations",
        json={"sku": "SKU-1", "quantity": 3, "reference": "order-1"},
    )

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "reference_conflict"


@pytest.mark.parametrize(
    ("path", "method"),
    [
        ("/v1/reservations/missing", "get"),
        ("/v1/reservations/missing/release", "post"),
    ],
)
async def test_missing_reservation_returns_404(
    client: httpx.AsyncClient,
    path: str,
    method: str,
) -> None:
    response = await client.request(method, path)

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "reservation_not_found"


@pytest.mark.parametrize(
    ("path", "payload"),
    [
        ("/v1/items", {"sku": " ", "name": "Item", "on_hand": 1}),
        ("/v1/items", {"sku": "SKU", "name": "Item", "on_hand": True}),
        (
            "/v1/items",
            {"sku": "SKU", "name": "Item", "on_hand": 1, "extra": "no"},
        ),
        (
            "/v1/reservations",
            {"sku": "SKU", "quantity": 0, "reference": "ref"},
        ),
    ],
)
async def test_invalid_requests_return_422(
    client: httpx.AsyncClient,
    path: str,
    payload: dict[str, object],
) -> None:
    response = await client.post(path, json=payload)

    assert response.status_code == 422


async def test_openapi_schema_lists_public_endpoints(
    client: httpx.AsyncClient,
) -> None:
    response = await client.get("/openapi.json")

    assert response.status_code == 200
    assert set(response.json()["paths"]) == {
        "/health",
        "/v1/items",
        "/v1/items/{sku}",
        "/v1/reservations",
        "/v1/reservations/{reservation_id}",
        "/v1/reservations/{reservation_id}/release",
    }
