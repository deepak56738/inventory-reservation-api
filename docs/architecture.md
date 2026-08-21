# Architecture notes

## Request flow

```text
HTTP request
    ↓
Pydantic schema validation
    ↓
InventoryService normalization and business operation
    ↓
InventoryRepository atomic state change
    ↓
Immutable response entity
    ↓
HTTP response schema
```

The layers are intentionally small, but each has a distinct responsibility:

- **Schemas** own the external HTTP contract and input limits.
- **Service** owns normalization and application-level validation.
- **Repository** owns consistency, idempotency, and atomic stock changes.
- **Domain entities** represent immutable inventory and reservation state.

## Idempotency

Clients send a stable `reference` when creating a reservation. The repository
indexes successful reservations by that reference.

- Repeating the same SKU and quantity returns the original reservation.
- Reusing the reference with a different SKU or quantity returns a conflict.
- Stock changes only when the reference is first accepted.

## Concurrency

Stock availability and reservation creation happen inside the same lock. A
request cannot observe available stock and then update it after another request
has already consumed it. The unit suite includes two concurrent reservation
attempts to verify that only one can claim the final stock.

## Storage boundary

The included repository stores data in memory, which keeps the service easy to
run and makes its consistency rules visible. State resets when the process
restarts. `InventoryRepository` is a protocol, so a PostgreSQL or Redis adapter
can replace the in-memory implementation without changing the service or HTTP
layers.
