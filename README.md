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

See `docs/architecture.md`, `docs/contracts.md`, `docs/ROLES.md` and `CONTRIBUTING.md`.

## Sponsors
Featherless AI (explanation narration), ArgosX (security scan), Graphify (repo context). Details added by M5.
