import pytest

from inventory_api.repository import InMemoryInventoryRepository
from inventory_api.service import InventoryService


@pytest.fixture
def service() -> InventoryService:
    return InventoryService(InMemoryInventoryRepository())
