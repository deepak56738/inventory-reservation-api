"""Domain errors exposed by the inventory service."""


class InventoryError(Exception):
    code = "inventory_error"


class ItemAlreadyExistsError(InventoryError):
    code = "item_already_exists"


class ItemNotFoundError(InventoryError):
    code = "item_not_found"


class ReservationNotFoundError(InventoryError):
    code = "reservation_not_found"


class InsufficientStockError(InventoryError):
    code = "insufficient_stock"


class ReferenceConflictError(InventoryError):
    code = "reference_conflict"
