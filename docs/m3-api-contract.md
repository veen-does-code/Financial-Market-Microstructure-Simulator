# M3 API contract draft (Pranav)

This draft describes the engine-backed API on `pranav/ws-broadcaster`. Review its
payload field names with M2, M4 and M5 before merging their components. Set
`BACKEND_MODE=stub` for the fixture-backed server; the default is `engine`.
The fixture file is `backend/fixtures/ws_events.json`.

## REST

| Method | Path | Body | Result |
|---|---|---|---|
| GET | `/health` | — | `{"status":"ok"}` |
| GET | `/api/v1/market` | — | Current top-of-book snapshot and simulation state |
| POST | `/api/v1/orders` | `OrderRequest` | `201` and `OrderView` |
| GET | `/api/v1/orders/{order_id}` | — | `OrderView`, or `404` |
| DELETE | `/api/v1/orders/{order_id}` | — | Cancelled `OrderView`, `404`, or `409` if no longer cancellable |
| POST | `/api/v1/simulation/start` | — | `SimulationView` |
| POST | `/api/v1/simulation/pause` | — | `SimulationView` |
| POST | `/api/v1/simulation/reset` | — | `SimulationView`; new `run_id` |
| POST | `/api/v1/simulation/speed` | `{"multiplier":2}` | `SimulationView`; multiplier must be `(0, 10]` |
| POST | `/api/v1/scenarios/{name}` | — | `ScenarioView` |

`OrderRequest` uses `symbol` (currently `DEMO` only; optional), `side` (`BUY`
or `SELL`), `type` (`MARKET` or `LIMIT`), positive integer `quantity`, and
`limit_price` as a decimal string for limit orders only. For example:

```json
{"symbol":"DEMO","side":"BUY","type":"LIMIT","quantity":10,"limit_price":"99.50"}
```

`OrderView` includes `order_id`, `run_id`, the submitted fields,
`filled_quantity`, `remaining_quantity`, `status`, `fills`, and `explanation`.
Statuses are `ACCEPTED`, `PARTIALLY_FILLED`, `FILLED`, `CANCELLED`, `UNFILLED`,
and `REJECTED`. Each fill carries `trade_id`, `resting_order_id`, decimal-string
`price`, integer `quantity`, and 1-based `sequence`. Validation returns FastAPI
`422` responses; unknown orders return `404`; invalid cancellation returns
`409` with a clear `detail`.

## WebSocket

Connect to `/ws/market`. The first message is a full `book_snapshot`. Every
message follows:

```json
{"event":"book_snapshot","timestamp":"2026-12-12T00:00:00Z","run_id":"...","payload":{}}
```

Events are `book_snapshot`, `trade`, `order_update`, `metrics_update`,
`scenario_update`, and `fill_explanation`. The fixture file contains one sample
of each. Prices are decimal strings and quantities are integers. The real
engine now supplies book snapshots, trades and order updates. Starting the
stub emits the five non-snapshot samples once, then static snapshots every
200 ms. Snapshots are capped at 5 Hz and 10 levels per side; real trade and
order events are sent immediately. A slow WebSocket client is disconnected
instead of silently losing events.

## Current implementation and integration handoffs

`GET /api/v1/market` includes `"mode":"engine"` by default. M1's engine matches
orders with integer ticks (0.01 per tick), and M3 converts prices to decimal
strings at the API boundary. The book is seeded at reset. User order fills and
maker updates come from actual engine trades. Start, pause and speed currently
control only the clock and snapshot stream; autonomous agents, scenarios and
live metrics still require M2's integration. Scenario triggers return `503`
until then. Live fill explanations still require M5.

With `BACKEND_MODE=stub`, the fixture server accepts limit orders and returns
market orders as `UNFILLED`. It does not match orders, create fills or change
the book; its sample trade stream is explicitly fixture data. It exists to let
M4 build the frontend against stable HTTP and WebSocket routes.

- **M1 (Aashir):** the merged `Engine`, `NewOrder`, `SubmitResult`, `Trade`,
  `ExecutionTrace`, `CancelResult` and `TICK_SIZE` are wired through M3's adapter.
- **M2:** confirm the market and per-order metrics output, including nulls when
  a mid-price or VWAP is unavailable. M3 will serialize prices at the boundary.
- **M4:** check the fixture and schema field names against TypeScript types;
  use the WebSocket envelope's `run_id` to discard old-run events after reset.
- **M5:** confirm the explanation output contract; M3 will publish
  `fill_explanation` from the verified trace and metrics.

The server must run with one uvicorn worker because state is in memory. The
current async route handlers call synchronous runtime methods without an
`await` during mutation; keep that serialization when connecting the engine.
Set `FRONTEND_ORIGINS` to a comma-separated list of deployed frontend origins.
