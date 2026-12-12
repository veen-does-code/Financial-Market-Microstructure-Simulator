# Contracts (freeze in hour 1, change only via team chat + owner approval)

## Python interfaces
| Interface | Signature | Owner |
|---|---|---|
| Engine | `submit(order) -> SubmitResult(order, trades, trace)`, `cancel(order_id)`, `snapshot(depth)` | M1 |
| Metrics | `market_metrics(snapshot, trades)`, `order_metrics(trace, reference_price, mid_after)` | M2 |
| Explain | `explain(trace, order_metrics) -> text`, optional `narrate(text)` | M5 |

## REST
- `GET /api/v1/market`
- `POST /api/v1/orders`
- `DELETE /api/v1/orders/{id}`, `GET /api/v1/orders/{id}`
- `POST /api/v1/simulation/start|pause|reset|speed`
- `POST /api/v1/scenarios/{name}` (LIQUIDITY_DROUGHT, NEWS_SHOCK, FLASH_CRASH)

## WebSocket `/ws/market`
Message: `{event, timestamp, run_id, payload}`. Full snapshot on connect, then incremental.
Events: `book_snapshot`, `trade`, `order_update`, `metrics_update`, `scenario_update`, `fill_explanation`.
Prices are decimal strings, quantities are integers.
