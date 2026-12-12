# M5 verification for PR #47

Tested on feature/anish through 27d1410 against main 74139f3, with the demo regression included. Repeat after integration changes.

| Check | Result |
| --- | --- |
| Backend CI command, Python 3.14 locally | 126 passed and five subtests passed. One Starlette TestClient deprecation warning. CI uses Python 3.12. |
| Node 24, TypeScript and production bundle | Two reducer tests passed. npm run build passed. |
| Seed 42, no provider key | Two deterministic REST replays passed, including reset, impact settlement and the flash crash comparison. |
| Live services | Vite served all three panels on 5173. Health and CORS passed on 18765. Another local process on 8000 returned 404 for /health. |
| React integration | Two automated runs with a temporary jsdom and native canvas harness, real React components, live Uvicorn REST and WebSocket. Buy, book and tape updates, chart pixel change, pending then settled impact, pause, speed, resume, three scenario events, scenario buy, sell, partial fill, resting limit cancellation, disconnect, reconnect and reset passed. Injected request failure showed an error and disabled duplicate clicks. |
| Narration | 17 tests passed. A mocked provider response rendered beside the deterministic explanation. One live attempt returned no accepted narration. Do not promise live AI output. |

The DOM harness is local QA tooling. It does not establish pixel correctness in a real browser. No hosted CI result, deployment, live AI success, manual rehearsal or recording is claimed.

## Repeat

Run the backend and frontend checks in the README. Run the sequence in [DEMO.md](DEMO.md) on an isolated server. To verify partial fills, reset and sell 650 at market while paused. Expect 600 filled and 50 unfilled. Reset again, place a buy limit at 95.00, cancel it and verify CANCELLED. Disconnect the socket, check the stale-data warning, reconnect and check the selected order. Reset and confirm the prior run disappears.

## Handoff for M4

When bringing in the dashboard redesign, mount FillExplanation in ExplanationSlot with the selected order, and MetricsPanel in MetricsSlot with metrics_update. Retain OrderTicket.onSubmitted, the reducer's order/run guards and the selected-order GET on reconnect. Use one set of experiment controls. Port ScenarioControls into Experiments or delegate to it, retaining the confirmed simulation response handler. Do not start a second socket. Later maker fills belong to the cumulative order history. The explanation describes only the original taker execution.
