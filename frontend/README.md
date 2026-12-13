# Market Lab — M4 frontend

Node.js 22.12+ recommended. Start the backend from `backend/` with `python -m uvicorn app.main:app --reload --workers 1` after installing requirements. From `frontend/`, run `npm install` and `npm run dev`. Live mode is the default; Vite proxies API and WebSocket requests to localhost:8000. Click Start in Market experiments to advance the initially paused simulation.

For offline fixture replay, set `VITE_DATA_MODE=fixture` in `.env.local` and restart Vite. For remote backend use `VITE_API_URL` and `VITE_WS_URL` and configure CORS. No automatic fixture fallback.

In development, open `/?demo=1` to try replay. To offer the same switch in a production demo, set `VITE_ENABLE_DEMO_REPLAY=true` before running `npm run build`. A default production build uses the live backend even when that query parameter is present.

Scenario controls call the three uppercase scenario names in the backend schema. Impact compares the locally observed pre-request snapshot with current market values; it is not a causal estimate or frozen final result. Metrics and explanation slots accept backend payloads for M5 integration. The current backend does not publish fill_explanation events.

## Checks

Run `npx prettier@3.6.2 --write src index.html vite.config.ts tsconfig.json README.md` and `npm run build`. Verify live connection, Start/Pause, trades, order submission, each scenario STARTED/ENDED, and reconnect. Reconnect does not recover missed trades, orders or scenario events. Do not commit `.env.local`, `node_modules` or `dist`.
