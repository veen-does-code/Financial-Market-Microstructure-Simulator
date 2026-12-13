# What did the next 100 units cost?

[Watch the YouTube demo](https://youtu.be/b3arXSnfgG4) · [View the final presentation](https://drive.google.com/file/d/1sjY8ECGdp-qpJz_kXn_0FFLnAZpIfhHh/view?usp=sharing)

The [ArgosX report](https://getargosx.com/r/gdgedyrg) shows a VibeScore of **100/100**, up from **82/100**. Security, accessibility and performance each scored **100/100**. The assessment covered only the public surface and excluded the backend.

## Reproduce the demo locally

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

## Recording setup for future takes

Open [local live workspace](http://127.0.0.1:5173/?demo=0) and look for **Connected** under the page title. Use the top navigation to switch between **Overview**, **Trading** and **Experiments**. If you see **Demo replay** or **Check practice order**, click **Open live workspace**. A practice order cannot produce a fill.

Record on an isolated local server. The [Render deployment](https://financial-market-microstructure-simulator.onrender.com/) shares a simulation with other visitors. Keep the local provider key unset for a repeatable fallback take.

On macOS, silence notifications, hide terminals and open the dashboard in its own window. Press **Shift–Command–5 → Record Selected Portion**. Frame only the dashboard. Under **Options**, choose a local save location and select your microphone for voiceover. Click **Record**.

## Presenter script • about 90 seconds

| Shot | Click and show | Say |
| --- | --- | --- |
| 1. Market in motion | **Experiments → Simulation controls → Start**. Return to **Overview**. Show **Price chart**, **Order book** and **Recent trades**. | “Traders and automated agents share one simulated exchange. Each trade on this chart comes from orders matching in the book.” |
| 2. Find the liquidity | **Experiments → Reset**. Wait for **PAUSED**. Go to **Trading** and point to 60 units at the best ask of ₹100.07. | “I want 100 units. Only 60 are available at the best price. What will the other 40 cost?” |
| 3. Place the order | In **Place an order**, choose **BUY**, **MARKET**, quantity **100**, then **Buy DEMO**. Under **My orders**, click the order ID and scroll to **Order explanation**. | “We bought 60 at ₹100.07 and 40 at ₹100.10. Our average was ₹100.082. The simulator records both fills in execution order.” |
| 4. Explain slippage | Point to the reference, spread cost, depth cost and pending impact. Hold this view for three seconds. | “The reference was ₹100.00. Crossing the spread cost seven paise per unit. Going deeper cost another 1.2 paise. That gives us 8.2 paise of slippage.” |
| 5. Let time pass | **Experiments → Simulation speed → 0.5× → Start**. Return to **Trading**. When the impact appears, use **Experiments → Pause**. | “Impact was pending until five simulation ticks passed. For this buy, the market moved up two paise from the reference.” |
| 6. Change the market | While paused, click **Flash crash** and check **FLASH_CRASH · STARTED**. Click **Start**. Switch to **Trading** and repeat **Buy DEMO** for 100 units about one second after starting. Wait for impact, then **Experiments → Pause**. | “I’m repeating the same order during a burst of selling. Watch what happens to the prices available for the next 100 units.” |
| 7. Compare | In **Trading → My orders**, select the first ID, then the second. Read the two slippage values on screen. In **Experiments → Market metrics**, expand **Bid depth** or **VWAP · 50 ticks**. | “The quantity stayed the same. The liquidity changed. The fills show us where the extra cost came from.” |

Manual clicks affect the second result. If the order costs less, describe that difference instead. To repeat, click **Experiments → Reset**. For a separate comparison, try **Liquidity drought** or **News shock** and inspect the metrics.

## Exact replay and fallback

From backend/ with the environment active, run `python -m pytest -q tests/test_demo_journey.py`. This uses the real REST app and controls tick timing. Buy at tick 0, start the crash at tick 5, buy again at tick 10 and read the second impact at tick 15.

| Seed 42 | Slippage per unit | Depth cost | Five-tick impact |
| --- | --- | --- | --- |
| First buy | ₹0.082 | ₹0.012 | ₹0.02 |
| Crash buy at tick 10 | ₹0.3235 | ₹0.2785 | ₹-1.14 |

For an optional AI take, restart the local backend with `--env-file .env` appended to the Uvicorn command. Repeat shots 2–5. After pausing, return to **Trading → Order explanation** and allow up to 20 seconds. If **Featherless AI · Plain language** appears, say “The AI can simplify the wording. The original figures stay visible for comparison.” Otherwise say “The simulator explains every recorded fill directly, even without an AI response.”

If the page shows **Reconnecting**, check [local health](http://127.0.0.1:18765/health), confirm both terminals are running and wait for **Connected**. A paused market cannot advance pending impact. A reset clears prior orders.

Stop with **Command–Control–Escape** or the menu bar stop button. Play the saved file offline. Check the spoken numbers against both order IDs, confirm the fill rows and impact are legible, and keep a backup copy. [Automated rehearsal results](QA.md) are separate from your recording.
