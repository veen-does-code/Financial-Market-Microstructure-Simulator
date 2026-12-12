# What did the next 100 units cost?

Use a private simulation session with no other clients submitting orders. Run the backend from backend/ with the virtual environment active and the frontend from frontend/ in another terminal. Follow the [platform setup](../README.md#run-locally) first. Stop existing servers before using these alternate ports.

### Windows PowerShell

Backend terminal in backend/

```powershell
$env:SIMULATION_SEED = "42"
$env:BACKEND_MODE = "simulation"
.\.venv\Scripts\python.exe -m uvicorn app.main:app --workers 1 --port 18765
```

Frontend terminal in frontend/

```powershell
$env:VITE_DATA_MODE = "backend"
$env:VITE_API_URL = "http://127.0.0.1:18765"
$env:VITE_WS_URL = "ws://127.0.0.1:18765/ws/market"
npm.cmd run dev -- --host 127.0.0.1 --port 5173 --strictPort
```

### macOS and Linux

```sh
SIMULATION_SEED=42 BACKEND_MODE=simulation python -m uvicorn app.main:app --workers 1 --port 18765
```

```sh
VITE_DATA_MODE=backend VITE_API_URL=http://127.0.0.1:18765 VITE_WS_URL=ws://127.0.0.1:18765/ws/market npm run dev -- --host 127.0.0.1 --port 5173 --strictPort
```

### Both platforms

Open http://127.0.0.1:5173. Confirm Live connection. To enable optional narration on a trusted local machine add --env-file .env to the backend command. Keep the terminal and environment file off screen.

## Presenter script

1. Select **Start**. “Each trade on the tape comes from orders meeting in the book.” Show the chart and top five depth on each side. Press **Reset** and wait for PAUSED with an empty order history.
2. Leave the simulation paused. Select **BUY**, **MARKET**, **100**, then **BUY DEMO**. Click the order ID. “Only 60 units were available at ₹100.07. The remaining 40 traded at ₹100.10.” Point to the two fill records.
3. “The arrival reference was ₹100.00. We averaged ₹100.082. The ₹0.082 cost per unit includes ₹0.07 to cross the spread and ₹0.012 for additional depth.” Show the pending impact.
4. Choose **0.5×** and press **Start**. “The simulator waits five market ticks to measure the move.” Look for ₹0.02. Narration arrives asynchronously. For a narrated walkthrough you can pause after settlement and wait up to 20 seconds, then resume. For the timed comparison continue immediately. If a validated Featherless paraphrase appears, show it beside the original. Otherwise explain that the verified figures remain available when AI is offline or its wording fails validation.
5. Press **Flash crash** and wait for FLASH_CRASH · STARTED. Observe selling and changing depth. Submit **BUY DEMO** again for 100, then pause after impact settles. Select each order ID to compare average, spread and depth costs. “The same quantity can cost more to execute when liquidity changes.” Use the actual values on screen. Manual timing changes the second result.
6. Press **Reset** before another run. For a separate experiment, press **Start**, **Liquidity drought**, then observe the metrics before placing another order.

## Exact replay and backup

Run this from backend/ to reproduce the comparison twice without relying on click timing.

```sh
python -m pytest -q tests/test_demo_journey.py
```

The test uses the real REST app and advances the clock explicitly. Submit at tick 0, start the crash at tick 5, buy again at tick 10 and read the second impact at tick 15.

| Seed 42 | Slippage per unit | Depth cost | Five-tick impact |
| --- | --- | --- | --- |
| First buy | ₹0.082 | ₹0.012 | ₹0.02 |
| Crash buy at tick 10 | ₹0.3235 | ₹0.2785 | ₹-1.14 |

If the dashboard shows Fixture replay, restart Vite with the backend environment above. Check /health on port 18765. Pending impact requires a running simulation. If the provider is unavailable, restart without --env-file and with FEATHERLESS_API_KEY unset. If the live sequence drifts, reset and repeat. Use the exact replay for numerical comparisons.

## Record a fallback on macOS

1. Use the no-key setup above for the most repeatable fallback. Open http://127.0.0.1:5173 in a separate window. Check **Live connection**, click **Reset** and make sure the ask starts at ₹100.07. Hide notifications and close any private tabs.
2. Press **Shift–Command–5**, select **Record Selected Portion** and drag the frame around the dashboard only. Under **Options**, choose a local save location and select a microphone only if you want voiceover. Click **Record**.
3. Click **Start**, show the moving chart and trades, then **Reset**. Leave the market paused. Choose **BUY → MARKET → 100 → BUY DEMO**. Click the new order ID and hold on the two fills and pending impact for three seconds.
4. Set **0.5×**, click **Start**, then show the updated impact. Click **Flash crash** and submit **BUY DEMO** again after STARTED appears. Pause once the second impact is visible. Select each order in turn. Read its actual cost figures aloud.
5. Stop with **Command–Control–Escape** or the menu bar stop button. Play the saved movie offline. Check both fill rows, cost labels, impact and scenario status are readable before saving the backup.
6. For a separate AI clip, restart the backend with --env-file .env on the trusted demo machine and repeat the first order. Record the optional paragraph only if it appears beside the original. Never show the environment file.

Two automated production-bundle rehearsals with real HTTP and WebSocket traffic passed after the synchronization fix. A separate provider-enabled run displayed accepted narration for the first order. See [QA](QA.md) for scope. These runs used a DOM harness. A manual screen recording is still outstanding.
