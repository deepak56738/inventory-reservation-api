"""HTTP request and response schemas."""

from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

Sku = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=64),
]
Name = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=120),
]
Reference = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=100),
]


class StrictRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class CreateItemRequest(StrictRequest):
    sku: Sku
    name: Name
    on_hand: int = Field(ge=0, le=1_000_000)


class CreateReservationRequest(StrictRequest):
    sku: Sku
    quantity: int = Field(ge=1, le=100_000)
    reference: Reference


class ItemResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    sku: str
    name: str
    on_hand: int
    reserved: int
    available: int


class ReservationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    reference: str
    sku: str
    quantity: int
    status: Literal["active", "released"]
    created_at: datetime
    released_at: datetime | None


class HealthResponse(BaseModel):
    status: Literal["ok"] = "ok"
    version: str


class ErrorDetail(BaseModel):
    code: str
    message: str


class ErrorResponse(BaseModel):
    error: ErrorDetail
