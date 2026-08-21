"""Immutable domain entities for inventory and reservations."""

from dataclasses import dataclass
from datetime import datetime
from typing import Literal

ReservationStatus = Literal["active", "released"]


@dataclass(frozen=True, slots=True)
class InventoryItem:
    sku: str
    name: str
    on_hand: int
    reserved: int = 0

    @property
    def available(self) -> int:
        return self.on_hand - self.reserved


@dataclass(frozen=True, slots=True)
class Reservation:
    id: str
    reference: str
    sku: str
    quantity: int
    status: ReservationStatus
    created_at: datetime
    released_at: datetime | None = None
