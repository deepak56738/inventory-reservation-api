from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from uuid import UUID

import pytest

from inventory_api.errors import (
    InsufficientStockError,
    ItemAlreadyExistsError,
    ItemNotFoundError,
    ReferenceConflictError,
    ReservationNotFoundError,
)
from inventory_api.repository import InMemoryInventoryRepository
from inventory_api.service import InventoryService


def test_creates_and_normalizes_an_item(service: InventoryService) -> None:
    created = service.create_item(
        sku="  widget-blue ",
        name="  Blue Widget  ",
        on_hand=8,
    )

    assert created.sku == "WIDGET-BLUE"
    assert created.name == "Blue Widget"
    assert created.on_hand == 8
    assert created.reserved == 0
    assert created.available == 8
    assert service.get_item(" widget-blue ") == created


def test_rejects_duplicate_sku(service: InventoryService) -> None:
    service.create_item(sku="SKU-1", name="Item", on_hand=5)

    with pytest.raises(ItemAlreadyExistsError, match="already exists"):
        service.create_item(sku="sku-1", name="Replacement", on_hand=2)


def test_lists_items_in_sku_order(service: InventoryService) -> None:
    service.create_item(sku="SKU-C", name="Third", on_hand=1)
    service.create_item(sku="SKU-A", name="First", on_hand=1)
    service.create_item(sku="SKU-B", name="Second", on_hand=1)

    assert [item.sku for item in service.list_items()] == [
        "SKU-A",
        "SKU-B",
        "SKU-C",
    ]


def test_missing_item_raises_domain_error(service: InventoryService) -> None:
    with pytest.raises(ItemNotFoundError, match="was not found"):
        service.get_item("missing")


def test_reserves_available_stock(service: InventoryService) -> None:
    service.create_item(sku="SKU-1", name="Item", on_hand=10)

    reservation = service.reserve(
        sku="sku-1",
        quantity=4,
        reference=" order-1001 ",
    )

    assert reservation.sku == "SKU-1"
    assert reservation.quantity == 4
    assert reservation.reference == "order-1001"
    assert reservation.status == "active"
    assert service.get_item("SKU-1").available == 6
    assert service.get_reservation(reservation.id) == reservation


def test_same_reference_is_idempotent(service: InventoryService) -> None:
    service.create_item(sku="SKU-1", name="Item", on_hand=10)

    first = service.reserve(sku="SKU-1", quantity=3, reference="order-1")
    retry = service.reserve(sku="SKU-1", quantity=3, reference="order-1")

    assert retry == first
    assert service.get_item("SKU-1").reserved == 3


@pytest.mark.parametrize(
    ("sku", "quantity"),
    [("SKU-2", 2), ("SKU-1", 3)],
)
def test_reference_cannot_be_reused_for_a_different_request(
    service: InventoryService,
    sku: str,
    quantity: int,
) -> None:
    service.create_item(sku="SKU-1", name="First", on_hand=10)
    service.create_item(sku="SKU-2", name="Second", on_hand=10)
    service.reserve(sku="SKU-1", quantity=2, reference="order-1")

    with pytest.raises(ReferenceConflictError, match="already used"):
        service.reserve(sku=sku, quantity=quantity, reference="order-1")


def test_rejects_reservation_above_available_stock(
    service: InventoryService,
) -> None:
    service.create_item(sku="SKU-1", name="Item", on_hand=3)

    with pytest.raises(InsufficientStockError, match="only 3 are available"):
        service.reserve(sku="SKU-1", quantity=4, reference="order-1")


def test_release_restores_stock_and_is_idempotent(service: InventoryService) -> None:
    service.create_item(sku="SKU-1", name="Item", on_hand=5)
    reservation = service.reserve(sku="SKU-1", quantity=4, reference="order-1")

    released = service.release(reservation.id)
    retry = service.release(reservation.id)

    assert released.status == "released"
    assert released.released_at is not None
    assert retry == released
    assert service.get_item("SKU-1").available == 5


@pytest.mark.parametrize("operation", ["get", "release"])
def test_missing_reservation_raises_domain_error(
    service: InventoryService,
    operation: str,
) -> None:
    with pytest.raises(ReservationNotFoundError, match="was not found"):
        if operation == "get":
            service.get_reservation("missing")
        else:
            service.release("missing")


@pytest.mark.parametrize(
    ("method", "kwargs", "message"),
    [
        ("create_item", {"sku": " ", "name": "Item", "on_hand": 1}, "sku"),
        ("create_item", {"sku": "SKU", "name": " ", "on_hand": 1}, "name"),
        ("reserve", {"sku": " ", "quantity": 1, "reference": "ref"}, "sku"),
        ("reserve", {"sku": "SKU", "quantity": 1, "reference": " "}, "reference"),
        ("get_reservation", {"reservation_id": " "}, "reservation_id"),
        ("release", {"reservation_id": " "}, "reservation_id"),
    ],
)
def test_rejects_blank_text_inputs(
    service: InventoryService,
    method: str,
    kwargs: dict[str, object],
    message: str,
) -> None:
    with pytest.raises(ValueError, match=message):
        getattr(service, method)(**kwargs)


@pytest.mark.parametrize(
    ("method", "kwargs", "error_type", "message"),
    [
        (
            "create_item",
            {"sku": "SKU", "name": "Item", "on_hand": -1},
            ValueError,
            "at least 0",
        ),
        (
            "create_item",
            {"sku": "SKU", "name": "Item", "on_hand": True},
            TypeError,
            "integer",
        ),
        (
            "reserve",
            {"sku": "SKU", "quantity": 0, "reference": "ref"},
            ValueError,
            "at least 1",
        ),
        (
            "reserve",
            {"sku": "SKU", "quantity": 1.5, "reference": "ref"},
            TypeError,
            "integer",
        ),
    ],
)
def test_rejects_invalid_integer_inputs(
    service: InventoryService,
    method: str,
    kwargs: dict[str, object],
    error_type: type[Exception],
    message: str,
) -> None:
    with pytest.raises(error_type, match=message):
        getattr(service, method)(**kwargs)


def test_repository_uses_injected_id_and_clock() -> None:
    created_at = datetime(2026, 8, 21, 9, 30, tzinfo=UTC)
    released_at = datetime(2026, 8, 21, 9, 45, tzinfo=UTC)
    timestamps = iter([created_at, released_at])
    repository = InMemoryInventoryRepository(
        id_factory=lambda: UUID("11111111-1111-1111-1111-111111111111"),
        clock=lambda: next(timestamps),
    )
    service = InventoryService(repository)
    service.create_item(sku="SKU-1", name="Item", on_hand=2)

    reservation = service.reserve(sku="SKU-1", quantity=1, reference="ref")
    released = service.release(reservation.id)

    assert reservation.id == "11111111-1111-1111-1111-111111111111"
    assert reservation.created_at == created_at
    assert released.released_at == released_at


def test_concurrent_requests_cannot_oversell_stock(service: InventoryService) -> None:
    service.create_item(sku="SKU-1", name="Item", on_hand=5)

    def attempt(reference: str) -> str:
        try:
            service.reserve(sku="SKU-1", quantity=4, reference=reference)
        except InsufficientStockError:
            return "rejected"
        return "reserved"

    with ThreadPoolExecutor(max_workers=2) as executor:
        results = list(executor.map(attempt, ["order-1", "order-2"]))

    assert sorted(results) == ["rejected", "reserved"]
    assert service.get_item("SKU-1").reserved == 4
