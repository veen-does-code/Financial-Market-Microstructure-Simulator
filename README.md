# Financial Market Microstructure Simulator

Team 900 LPA built this virtual exchange for HackOdisha 6.0. Submit a simulated order, inspect which resting quotes it consumed, then compare the cost of crossing the spread with the extra cost of walking the book. No real money or external market feed is involved.

## Features and architecture

- A synchronous Python matching engine handles market and limit orders, price-time priority, partial fills and cancellation. One price tick is ₹0.01. API prices are decimal strings.
- Seeded market makers, noise traders and momentum agents share the book with human orders. Start, pause, reset, change speed or trigger liquidity drought, news shock and flash crash.
- FastAPI serves orders and market snapshots. A single simulation loop publishes trades, order updates, metrics, scenarios and explanations through /ws/market.
- The React and TypeScript dashboard uses Vite, Tailwind CSS and Lightweight Charts. Select an order ID to see recorded fills, deterministic execution costs and the signed move five simulation ticks later.
- M2 tracks initial taker executions. A resting order can fill later as a maker. The order history includes those fills, while its original explanation describes submission time.

See [architecture](docs/architecture.md), [contracts](docs/contracts.md), the [M3 API draft](docs/m3-api-contract.md) and [contributing guide](CONTRIBUTING.md). The live API now includes explanation text plus structured fill_explanation on real user orders. The matching WebSocket payload includes order_id, text, narrated, numbers, order_metrics and impact_status. Explicit tick fields retain tick units.

## Run locally

Use Python 3.12 (the CI version) and Node.js 22.12 or newer with npm. Open two terminals in the repository root. Run the backend in the first and the frontend in the second. Stop a running server with Ctrl+C before reusing its terminal for tests.

### Windows PowerShell

Backend terminal

```powershell
cd backend
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
$env:SIMULATION_SEED = "42"
$env:BACKEND_MODE = "simulation"
python -m uvicorn app.main:app --workers 1 --port 8000
```

If the Python launcher is missing, use a verified Python 3.12 executable instead of `py -3.12`. If PowerShell blocks activation, skip Activate.ps1 and replace each subsequent `python` command with `.\.venv\Scripts\python.exe`, including installation and tests. No execution policy change is required.

Frontend terminal

```powershell
Invoke-RestMethod http://127.0.0.1:8000/health
cd frontend
npm.cmd ci
$env:VITE_DATA_MODE = "backend"
npm.cmd run dev
```

The environment variables apply to the current terminal and child processes. Open a fresh terminal to clear these session overrides. See [Python virtual environments](https://docs.python.org/3.12/library/venv.html) and [PowerShell environment variables](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_environment_variables).

### macOS and Linux

Backend terminal

```sh
cd backend
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
SIMULATION_SEED=42 BACKEND_MODE=simulation python -m uvicorn app.main:app --workers 1 --port 8000
```

Check http://127.0.0.1:8000/health. State is in memory, so use one worker. In a second terminal:

```sh
cd frontend
npm ci
VITE_DATA_MODE=backend npm run dev
```

### Both platforms

Open http://localhost:5173. The development proxy targets localhost:8000. Without VITE_DATA_MODE=backend the frontend runs in fixture mode and does not submit real simulation orders. See [the demo guide](docs/DEMO.md) for alternate ports and the seed-42 walkthrough.

### Configuration

| Variable | Purpose |
| --- | --- |
| BACKEND_MODE | simulation by default, engine for matching only, stub for fixtures |
| SIMULATION_SEED | Defaults to 42 |
| FRONTEND_ORIGINS | Comma-separated CORS origins |
| FEATHERLESS_API_KEY | Optional backend-only narration credential |
| VITE_DATA_MODE | backend for live orders or fixture for replay |
| VITE_API_URL, VITE_WS_URL | Optional HTTP origin and complete WebSocket URL when bypassing the Vite proxy |

Use the example environment files as templates. To load backend/.env, add --env-file .env to the uvicorn command while in backend/. Never put secrets in VITE variables. Use a trusted local session for the demo. State is shared across connected clients and resets discard history.

## Verify

Run from backend/ with the virtual environment active:

```sh
python -m pytest -q
python -m pytest -q tests/test_demo_journey.py
```

Run from frontend/:

```sh
node --experimental-strip-types --test tests/explanations.test.mjs
npm run build
```

In PowerShell use `npm.cmd run build`. The build includes TypeScript checking.

A fresh macOS checkout was tested with Python 3.14 and Node 24. Windows still needs a native run. Each Windows teammate should verify installation, the health response, Live connection, a 100-unit market buy while paused, impact after Start, reset, both test commands and the build. Record Python and Node versions and any failing step without sharing secrets. See [QA results](docs/QA.md) for coverage and remaining checks.

## Deploy on Railway

The root [Dockerfile](Dockerfile) builds the React dashboard and serves it from
the same FastAPI process as `/api/v1` and `/ws/market`. The browser therefore
uses the public origin for HTTP and WSS. The container binds Railway's `PORT`
with **one Uvicorn worker**; keep the service at one replica because the engine
and simulation state live in memory.

1. In Railway, create a service from this GitHub repository with the repository
   root as its source. Railway detects the root Dockerfile. Select
   `pranav/realtime-deploy` for a preview, then change to `main` after its PR
   is merged.
2. Set `BACKEND_MODE=simulation` and `SIMULATION_SEED=42` as service variables.
   `FEATHERLESS_API_KEY` is optional and must be entered as a private service
   variable if narration is required. No frontend URL variables are needed.
3. Add `/health` as the health check path. Under **Settings → Networking →
   Public Networking**, generate a Railway domain.
4. Verify `https://<domain>/health` returns `{"status":"ok"}`, the root URL
   loads the dashboard, and its connection status becomes **Live**. Start the
   simulation and confirm book, trade, scenario, and order events arrive.

The public demo is one shared session: any visitor can submit orders or reset
the market. A new process starts a fresh in-memory session. Railway's
[Dockerfile](https://docs.railway.com/builds/dockerfiles),
[service](https://docs.railway.com/services), and
[public networking](https://docs.railway.com/networking/public-networking)
guides cover the dashboard steps.

## Team and project layout

| Role | Responsibilities |
| --- | --- |
| M1 | backend/app/engine matching, order book and traces |
| M2 | backend/app/simulation, scenarios and analytics/metrics.py |
| M3 | FastAPI, models, realtime transport and deployment |
| M4 | frontend/src dashboard, order ticket, book, chart and tape |
| M5 | Explanation and narration, execution panel, controls, metrics, sponsor verification and demo |

Tests live in backend/tests and frontend/tests. Project notes are in docs/ and backend CI is in .github/workflows/.

## Sponsor status

- **Featherless AI** is optional. After impact settles, the backend can send a bounded user execution summary to Qwen/Qwen2.5-7B-Instruct. Only approved wording changes that keep values in their original sentences are shown. The deterministic explanation always remains. A live response passed validation and appeared beside the original in the React panel. Rate limits, timeouts and unchanged wording still fall back to the original.
- **Graphify** is connected to this repository. The workspace `financial-market-microstructure-simulator` indexed `main` successfully (686 nodes: functions and files, 1 of 1 repositories indexed, 100% success). We use its code graph to trace callers, dependencies and change impact. Screenshot: [docs/assets/graphify-overview.png](docs/assets/graphify-overview.png). The index covers `main` only and the Free plan indexes only the README from documentation.
- **ArgosX** has no verified report or score yet. Gnani voice entry is deferred. Orders use the manual ticket.
