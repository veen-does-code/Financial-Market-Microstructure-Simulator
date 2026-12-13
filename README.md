# Financial Market Microstructure Simulator

[Open Market Lab](https://financial-market-microstructure-simulator.onrender.com/) · [Explore the sample replay](https://financial-market-microstructure-simulator.onrender.com/?demo=1) · [Rehearse locally](docs/DEMO.md) · [Watch the YouTube demo](https://youtu.be/b3arXSnfgG4) · [View the final presentation](https://drive.google.com/file/d/1sjY8ECGdp-qpJz_kXn_0FFLnAZpIfhHh/view?usp=sharing)

The live deployment shares one market across visitors. Use the sample replay for a walkthrough without affecting other sessions.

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

Open http://localhost:5173. The development proxy targets 127.0.0.1:8000. The homepage opens in **Demo replay** with sample trades and practice orders. Choose **Open live workspace** (`?demo=0`) to connect to the simulation. Refresh preserves live mode. Choose **Explore demo replay** to return. See [the demo guide](docs/DEMO.md) for alternate ports and the seed-42 walkthrough.

### Configuration

| Variable | Purpose |
| --- | --- |
| BACKEND_MODE | simulation by default, engine for matching only, stub for fixtures |
| SIMULATION_SEED | Defaults to 42 |
| FRONTEND_ORIGINS | Comma-separated CORS origins |
| FEATHERLESS_API_KEY | Optional backend-only narration credential |
| VITE_DATA_MODE | backend enables switching from replay to live orders, fixture restricts the app to replay |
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

## Team and project layout

| Role | Responsibilities |
| --- | --- |
| M1 | backend/app/engine matching, order book and traces |
| M2 | backend/app/simulation, scenarios and analytics/metrics.py |
| M3 | FastAPI, models, realtime transport and deployment |
| M4 | frontend/src dashboard, order ticket, book, chart and tape |
| M5 | Explanation and narration, execution panel, controls, metrics, sponsor verification and demo |

Tests live in backend/tests and frontend/tests. Project notes are in docs/ and backend CI is in .github/workflows/.

## Sponsor tracks used

Market Lab uses three sponsor technologies: Featherless AI, Graphify and ArgosX.

| Sponsor | Where we used it | Purpose |
| --- | --- | --- |
| Featherless AI | Trade explanation panel | AI-powered explanations of order execution |
| Graphify | Development and codebase analysis | Understanding code dependencies and integration |
| ArgosX | Deployed website | Public-surface security, accessibility and performance assessment |

### 1. Featherless AI

**Where:** backend analytics and the frontend execution explanation panel.

- Uses `Qwen/Qwen2.5-7B-Instruct` through the Featherless API.
- Converts technical execution explanations into easier-to-understand language.
- Validates financial numbers before any AI-generated narration is shown. Only approved wording changes that keep values in their original sentences are displayed.
- Keeps the deterministic explanation whenever AI is unavailable, rate limited, times out or returns unchanged wording.

**What to tell judges:** we use Featherless AI to make complex financial execution details understandable without compromising numerical accuracy.

**How to see it:** open the live workspace, execute a market order, start the simulation and select the order explanation after the five-tick impact settles. The optional AI narration appears beside the original when it is available and validated. The API key is backend-only (`FEATHERLESS_API_KEY`).

### 2. Graphify

**Where:** repository analysis and development workflow.

- Connected this GitHub repository to Graphify.
- Indexed `main` with **686 nodes** (functions and files), 1 of 1 repositories, **100% indexing success**.
- Used the code graph to understand function dependencies, callers and the impact of code changes.
- Helped analyze how the matching engine, simulation, API and explanation engine fit together.

**What to tell judges:** we used Graphify to understand our codebase architecture and dependencies, which made integration and debugging easier.

**Evidence:**

![Graphify code graph of the repository, showing the most connected parts: Engine, Simulation, NewOrder, main.tsx, EngineRuntime and SimConfig](docs/assets/graphify-graph.png)

[Graphify indexing screenshot](docs/assets/graphify-overview.png). The index covers `main` only, and the Free plan indexes only the README from the documentation.

### 3. ArgosX

**Where:** security and quality assessment of the deployed application.

| Metric | Before | After |
| --- | ---: | ---: |
| VibeScore | 82 | 100 |
| Security | 72 | 100 |
| Accessibility | 89 | 100 |
| Performance | 100 | 100 |

The assessment covered the public surface only and excluded the backend. We addressed the findings by improving security headers, SEO metadata and accessibility.

**What to tell judges:** we used ArgosX to assess and improve our deployed application, raising our public-surface VibeScore from 82 to 100.

**Evidence:** [final ArgosX report](https://getargosx.com/r/gdgedyrg).
