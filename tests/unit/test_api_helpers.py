from fastapi import status

from inventory_api.api import _status_for_error
from inventory_api.errors import InventoryError


def test_generic_inventory_error_maps_to_bad_request() -> None:
    result = _status_for_error(InventoryError("invalid request"))

    assert result == status.HTTP_400_BAD_REQUEST
