"""Application service containing input normalization and business operations."""

from inventory_api.domain import InventoryItem, Reservation
from inventory_api.repository import InventoryRepository


class InventoryService:
    def __init__(self, repository: InventoryRepository) -> None:
        self._repository = repository

    def create_item(self, *, sku: str, name: str, on_hand: int) -> InventoryItem:
        normalized_sku = _required_text(sku, field_name="sku").upper()
        normalized_name = _required_text(name, field_name="name")
        _require_integer(on_hand, field_name="on_hand", minimum=0)
        return self._repository.create_item(
            InventoryItem(
                sku=normalized_sku,
                name=normalized_name,
                on_hand=on_hand,
            )
        )

    def get_item(self, sku: str) -> InventoryItem:
        return self._repository.get_item(_required_text(sku, field_name="sku").upper())

    def list_items(self) -> list[InventoryItem]:
        return self._repository.list_items()

    def reserve(self, *, sku: str, quantity: int, reference: str) -> Reservation:
        _require_integer(quantity, field_name="quantity", minimum=1)
        return self._repository.create_reservation(
            sku=_required_text(sku, field_name="sku").upper(),
            quantity=quantity,
            reference=_required_text(reference, field_name="reference"),
        )

    def get_reservation(self, reservation_id: str) -> Reservation:
        return self._repository.get_reservation(
            _required_text(reservation_id, field_name="reservation_id")
        )

    def release(self, reservation_id: str) -> Reservation:
        return self._repository.release_reservation(
            _required_text(reservation_id, field_name="reservation_id")
        )


def _required_text(value: str, *, field_name: str) -> str:
    normalized = value.strip()
    if not normalized:
        raise ValueError(f"{field_name} must not be empty")
    return normalized


def _require_integer(value: int, *, field_name: str, minimum: int) -> None:
    if isinstance(value, bool) or not isinstance(value, int):
        raise TypeError(f"{field_name} must be an integer")
    if value < minimum:
        raise ValueError(f"{field_name} must be at least {minimum}")
