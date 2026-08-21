"""Repository contract and thread-safe in-memory implementation."""

from collections.abc import Callable
from dataclasses import replace
from datetime import UTC, datetime
from threading import RLock
from typing import Protocol
from uuid import UUID, uuid4

from inventory_api.domain import InventoryItem, Reservation
from inventory_api.errors import (
    InsufficientStockError,
    ItemAlreadyExistsError,
    ItemNotFoundError,
    ReferenceConflictError,
    ReservationNotFoundError,
)


class InventoryRepository(Protocol):
    def create_item(self, item: InventoryItem) -> InventoryItem: ...

    def get_item(self, sku: str) -> InventoryItem: ...

    def list_items(self) -> list[InventoryItem]: ...

    def create_reservation(
        self,
        *,
        sku: str,
        quantity: int,
        reference: str,
    ) -> Reservation: ...

    def get_reservation(self, reservation_id: str) -> Reservation: ...

    def release_reservation(self, reservation_id: str) -> Reservation: ...


class InMemoryInventoryRepository:
    """Atomic in-process storage suitable for the standalone demo service."""

    def __init__(
        self,
        *,
        id_factory: Callable[[], UUID] = uuid4,
        clock: Callable[[], datetime] | None = None,
    ) -> None:
        self._items: dict[str, InventoryItem] = {}
        self._reservations: dict[str, Reservation] = {}
        self._reference_index: dict[str, str] = {}
        self._id_factory = id_factory
        self._clock = clock or (lambda: datetime.now(UTC))
        self._lock = RLock()

    def create_item(self, item: InventoryItem) -> InventoryItem:
        with self._lock:
            if item.sku in self._items:
                raise ItemAlreadyExistsError(f"item '{item.sku}' already exists")
            self._items[item.sku] = item
            return item

    def get_item(self, sku: str) -> InventoryItem:
        with self._lock:
            try:
                return self._items[sku]
            except KeyError as exc:
                raise ItemNotFoundError(f"item '{sku}' was not found") from exc

    def list_items(self) -> list[InventoryItem]:
        with self._lock:
            return sorted(self._items.values(), key=lambda item: item.sku)

    def create_reservation(
        self,
        *,
        sku: str,
        quantity: int,
        reference: str,
    ) -> Reservation:
        with self._lock:
            existing_id = self._reference_index.get(reference)
            if existing_id is not None:
                existing = self._reservations[existing_id]
                if existing.sku == sku and existing.quantity == quantity:
                    return existing
                raise ReferenceConflictError(
                    f"reference '{reference}' is already used by another request"
                )

            item = self.get_item(sku)
            if item.available < quantity:
                message = (
                    f"requested {quantity} units but only "
                    f"{item.available} are available"
                )
                raise InsufficientStockError(
                    message
                )

            reservation = Reservation(
                id=str(self._id_factory()),
                reference=reference,
                sku=sku,
                quantity=quantity,
                status="active",
                created_at=self._clock(),
            )
            self._items[sku] = replace(item, reserved=item.reserved + quantity)
            self._reservations[reservation.id] = reservation
            self._reference_index[reference] = reservation.id
            return reservation

    def get_reservation(self, reservation_id: str) -> Reservation:
        with self._lock:
            try:
                return self._reservations[reservation_id]
            except KeyError as exc:
                raise ReservationNotFoundError(
                    f"reservation '{reservation_id}' was not found"
                ) from exc

    def release_reservation(self, reservation_id: str) -> Reservation:
        with self._lock:
            reservation = self.get_reservation(reservation_id)
            if reservation.status == "released":
                return reservation

            item = self.get_item(reservation.sku)
            released = replace(
                reservation,
                status="released",
                released_at=self._clock(),
            )
            self._items[item.sku] = replace(
                item,
                reserved=item.reserved - reservation.quantity,
            )
            self._reservations[reservation_id] = released
            return released
