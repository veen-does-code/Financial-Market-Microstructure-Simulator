# Financial Market Microstructure Simulator

A virtual stock exchange where users and automated agents trade through a matching engine, market scenarios change conditions, and every fill is explained from recorded execution data. Built for HackOdisha 6.0.

## Structure
```
backend/    FastAPI app: engine, simulation, analytics, api, models, realtime, tests
frontend/   React + TypeScript dashboard
docs/       architecture, contracts, roles, demo script
.github/    PR template and CI
```

## Run backend
```
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --workers 1
pytest
```
## Run frontend

Prerequisites: Node.js 22.12 or newer and npm.

```bash
cd frontend
npm install
npm run dev
```

Open http://localhost:5173 in your browser.

The frontend runs in fixture mode by default, so no backend connection is required.

To verify the production build:

```bash
npm run build
```

See `docs/architecture.md`, `docs/contracts.md`, `docs/ROLES.md` and `CONTRIBUTING.md`.

## Sponsors
Featherless AI (explanation narration), ArgosX (security scan), Graphify (repo context). Details added by M5.
