"""FastAPI application and HTTP routes."""

from fastapi import FastAPI, status
from fastapi.responses import JSONResponse
from starlette.requests import Request

from inventory_api.errors import (
    InsufficientStockError,
    InventoryError,
    ItemAlreadyExistsError,
    ItemNotFoundError,
    ReferenceConflictError,
    ReservationNotFoundError,
)
from inventory_api.repository import InMemoryInventoryRepository, InventoryRepository
from inventory_api.schemas import (
    CreateItemRequest,
    CreateReservationRequest,
    ErrorDetail,
    ErrorResponse,
    HealthResponse,
    ItemResponse,
    ReservationResponse,
)
from inventory_api.service import InventoryService

APP_VERSION = "1.0.0"


def create_app(repository: InventoryRepository | None = None) -> FastAPI:
    service = InventoryService(repository or InMemoryInventoryRepository())
    app = FastAPI(
        title="Inventory Reservation API",
        summary="Reserve and release stock with idempotent request references.",
        version=APP_VERSION,
        docs_url="/docs",
        redoc_url="/redoc",
    )
    app.state.inventory_service = service

    @app.exception_handler(InventoryError)
    async def handle_inventory_error(
        _request: Request,
        exc: InventoryError,
    ) -> JSONResponse:
        response_status = _status_for_error(exc)
        payload = ErrorResponse(
            error=ErrorDetail(code=exc.code, message=str(exc))
        ).model_dump()
        return JSONResponse(status_code=response_status, content=payload)

    @app.get(
        "/health",
        response_model=HealthResponse,
        tags=["system"],
        summary="Check service health",
    )
    def health() -> HealthResponse:
        return HealthResponse(version=APP_VERSION)

    @app.post(
        "/v1/items",
        response_model=ItemResponse,
        status_code=status.HTTP_201_CREATED,
        responses={status.HTTP_409_CONFLICT: {"model": ErrorResponse}},
        tags=["inventory"],
        summary="Create an inventory item",
    )
    def create_item(request: CreateItemRequest) -> ItemResponse:
        item = service.create_item(
            sku=request.sku,
            name=request.name,
            on_hand=request.on_hand,
        )
        return ItemResponse.model_validate(item)

    @app.get(
        "/v1/items",
        response_model=list[ItemResponse],
        tags=["inventory"],
        summary="List inventory items",
    )
    def list_items() -> list[ItemResponse]:
        return [ItemResponse.model_validate(item) for item in service.list_items()]

    @app.get(
        "/v1/items/{sku}",
        response_model=ItemResponse,
        responses={status.HTTP_404_NOT_FOUND: {"model": ErrorResponse}},
        tags=["inventory"],
        summary="Get one inventory item",
    )
    def get_item(sku: str) -> ItemResponse:
        return ItemResponse.model_validate(service.get_item(sku))

    @app.post(
        "/v1/reservations",
        response_model=ReservationResponse,
        status_code=status.HTTP_201_CREATED,
        responses={
            status.HTTP_404_NOT_FOUND: {"model": ErrorResponse},
            status.HTTP_409_CONFLICT: {"model": ErrorResponse},
        },
        tags=["reservations"],
        summary="Reserve available stock",
    )
    def create_reservation(
        request: CreateReservationRequest,
    ) -> ReservationResponse:
        reservation = service.reserve(
            sku=request.sku,
            quantity=request.quantity,
            reference=request.reference,
        )
        return ReservationResponse.model_validate(reservation)

    @app.get(
        "/v1/reservations/{reservation_id}",
        response_model=ReservationResponse,
        responses={status.HTTP_404_NOT_FOUND: {"model": ErrorResponse}},
        tags=["reservations"],
        summary="Get one reservation",
    )
    def get_reservation(reservation_id: str) -> ReservationResponse:
        reservation = service.get_reservation(reservation_id)
        return ReservationResponse.model_validate(reservation)

    @app.post(
        "/v1/reservations/{reservation_id}/release",
        response_model=ReservationResponse,
        responses={status.HTTP_404_NOT_FOUND: {"model": ErrorResponse}},
        tags=["reservations"],
        summary="Release reserved stock",
    )
    def release_reservation(reservation_id: str) -> ReservationResponse:
        reservation = service.release(reservation_id)
        return ReservationResponse.model_validate(reservation)

    return app


def _status_for_error(error: InventoryError) -> int:
    if isinstance(error, (ItemNotFoundError, ReservationNotFoundError)):
        return status.HTTP_404_NOT_FOUND
    if isinstance(
        error,
        (
            InsufficientStockError,
            ItemAlreadyExistsError,
            ReferenceConflictError,
        ),
    ):
        return status.HTTP_409_CONFLICT
    return status.HTTP_400_BAD_REQUEST


app = create_app()
