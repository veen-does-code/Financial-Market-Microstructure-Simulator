# M5 verification after PRs #47 and #48

Tested the feature/anish runtime at 2da2318 against main e896605. Repeat after PR #49 merges.

| Check | Result |
| --- | --- |
| Backend CI command, Python 3.14 locally | 129 passed and five subtests passed. One Starlette TestClient deprecation warning. CI uses Python 3.12. |
| Node 24, TypeScript and production bundle | Two reducer tests passed. npm run build passed. |
| Seed 42, no provider key | Two deterministic REST replays passed, including reset, impact settlement and the flash crash comparison. |
| Live services | Vite served all three panels on 5173. Health and CORS passed on 18765. Another local process on 8000 returned 404 for /health. |
| React integration | Two automated runs with a temporary jsdom and native canvas harness, real React components, live Uvicorn REST and WebSocket. Buy, book and tape updates, chart pixel change, pending then settled impact, pause, speed, resume, three scenario events, scenario buy, sell, partial fill, resting limit cancellation, disconnect, reconnect and reset passed. Injected request failure showed an error and disabled duplicate clicks. |
| Narration | 18 tests passed. A live Qwen/Qwen2.5-7B-Instruct response passed validation and rendered beside the original in React. HTTP 429, timeout and identical output were also observed during diagnosis. |

The DOM harness is local QA tooling. It does not establish pixel correctness in a real browser. No hosted CI result, deployment, manual rehearsal or recording is claimed.

## Rehearsal and compatibility checks

- Two automated no-key runs used the production bundle in a DOM and canvas harness with a real Uvicorn server. Each started the simulation, reset, submitted 100 units at tick 0, triggered FLASH_CRASH at tick 5, bought 100 again at tick 10, verified impact at tick 15, compared both selected orders and reset. Slippage was ₹0.082 and ₹0.3235 respectively.
- In a separate provider-enabled run the first order displayed approved narration. The second order still had deterministic text alone when checked. The previous prompt permitted an unchanged original, rejected by the identity check. The new prompt requires the first phrase to change. Every sentence is still compared with its original and approved variant.
- A clean tracked-file export at ec2dcdb passed macOS virtual environment creation, activation, installation, 127 backend tests before the two new regressions, npm ci, two reducer tests, build, both startups and health. PowerShell and native Windows execution remain unverified.

## M3 handoff for #33

**High demo priority.** With simulation running at 2×, trigger Flash crash, submit a market buy and pause after impact. Previously the dashboard sometimes stayed RUNNING even though GET /api/v1/market returned PAUSED. The same missing snapshot affected speed changes while paused. An older queued snapshot could outlive the REST update because idle ticks skipped broadcast.

In backend/app/api/engine_runtime.py, pause and set_speed now mark the runtime dirty for the next snapshot. Both regression tests failed before the change and passed afterward. Run `python -m pytest -q tests/test_simulation_sync.py` from backend/ to check queued state on two clients and paused speed changes. Keep #33 open until verified on merged code.

## Repeat

Run the backend and frontend checks in the README. Run the sequence in [DEMO.md](DEMO.md) on an isolated server. To verify partial fills, reset and sell 650 at market while paused. Expect 600 filled and 50 unfilled. Reset again, place a buy limit at 95.00, cancel it and verify CANCELLED. Disconnect the socket, check the stale-data warning, reconnect and check the selected order. Reset and confirm the prior run disappears.

## Handoff for M4

When bringing in the dashboard redesign, mount FillExplanation in ExplanationSlot with the selected order, and MetricsPanel in MetricsSlot with metrics_update. Retain OrderTicket.onSubmitted, the reducer's order/run guards and the selected-order GET on reconnect. Use one set of experiment controls. Port ScenarioControls into Experiments or delegate to it, retaining the confirmed simulation response handler. Do not start a second socket. Later maker fills belong to the cumulative order history. The explanation describes only the original taker execution.
