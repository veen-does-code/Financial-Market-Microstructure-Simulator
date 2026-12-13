# Market Lab release QA • 13 December 2026

## Release QA for [PR #61](https://github.com/veen-does-code/Financial-Market-Microstructure-Simulator/pull/61) • merge `af99105`

No regressions observed. Keep #39 closed. All market changes ran against isolated local servers using the production frontend and seed 42.

### Render and external links • read-only

| Check | Result | Evidence |
| --- | --- | --- |
| Production assets | PASS | Render served `index-uXsse-Uf.js`, `index-CLfdrlxa.css` and the favicon byte-for-byte identical to the local build. |
| Default homepage | PASS | Chrome showed Demo replay with a populated price line, volume bars, quotes, order book and recent trades. |
| Workspace switching and history | PASS | Trading stayed selected entering live mode and after refresh. Experiments stayed selected returning to demo, going back to live, going forward and refreshing. |
| Initial live data | PASS | WebSocket delivered a book snapshot. Metrics showed ₹100.00 mid-price and 300 units of depth on each side. Local paused connections also received book and metrics before any tick. |
| GitHub, YouTube, presentation and ArgosX | PASS | All four links returned HTTP 200 with expected page titles. Link checks covered reachability only. |

### Local browser checks

| Check | Result | Evidence |
| --- | --- | --- |
| Definitions | PASS | Hover and touch opened Best bid. Keyboard Tab opened Best ask. |
| Mobile layout | PASS | In Chrome touch emulation the popup fit at 375 px. Overview, Trading and Experiments had no horizontal page overflow at 320, 375 or 414 px. Physical devices were not tested. |
| Drafts and submission safety | PASS | Reload restored a saved ₹100.07 limit draft for reuse. A 250-unit demo draft loaded in live Trading. Both loads left zero orders and sent no order request. |
| Replay and snapshots | PASS | Pausing held the saved and current last trade at ₹100.45. After resume the latest moved to ₹100.20 while the saved value stayed fixed. Replace snapshot captured ₹100.20. |
| Tab history | PASS | Back selected Trading and Forward restored Experiments within live mode. |
| Missed trades | PASS | Forced a disconnect at ₹100.07 and bought through ₹100.10 and ₹100.13 while disconnected. Reconnection delivered book and metrics. The displayed ₹100.13 matched the REST market response. |
| Market order, explanation and impact | PASS | 60 at ₹100.07 and 40 at ₹100.10 averaged ₹100.082. Spread cost ₹0.07 plus depth cost ₹0.012 matched slippage ₹0.082. Five-tick impact changed from pending to ₹0.02. |
| Limit orders and cancellation | PASS | ₹90 rested, ₹101 filled fully and ₹100.07 filled 60 of 100. Cancelling the remainder preserved the 60 filled units. |
| Narration and fallback | PASS | Live Featherless wording retained the original figures beside the deterministic explanation. Without a key the original remained available. Automated tests covered timeouts and invalid responses. |
| Scenarios and controls | PASS | Liquidity drought, news shock and flash crash each started. Metrics held during pause and changed on resume. The server confirmed 2× speed. Reset cleared scenario, orders and explanation and restored depth. |
| Trade history | PASS | Recent trades displayed times, sides, prices and sizes after the simulation ran. |

### Automated checks

- **PASS** — Python 3.14 ran 149 tests and five subtests. One Starlette TestClient deprecation warning concerned httpx.
- **PASS** — All three Node frontend tests passed, including missed-trade recovery.
- **PASS** — TypeScript checking and the Vite production build succeeded.

## Earlier QA for [PR #58](https://github.com/veen-does-code/Financial-Market-Microstructure-Simulator/pull/58) • merge `23d59e6`

All requested checks passed on 13 December 2026. No regressions observed. Issue #39 is ready for closure.

### [Render deployment](https://financial-market-microstructure-simulator.onrender.com/) • read-only

- Health returned `ok`. The deployed JavaScript and CSS matched the merged production build byte for byte.
- Chrome opened the root URL in **Demo replay** with a populated price line, volume bars and a last trade of ₹100.45.
- **Open live workspace** selected `?demo=0`. The dashboard showed **Connected** and received a WebSocket book snapshot both before and after refresh. **Explore demo replay** returned to `?demo=1`, which persisted after refresh.
- The [GitHub repository](https://github.com/veen-does-code/Financial-Market-Microstructure-Simulator), [YouTube demo](https://youtu.be/b3arXSnfgG4), [presentation](https://drive.google.com/file/d/1sjY8ECGdp-qpJz_kXn_0FFLnAZpIfhHh/view?usp=sharing) and [ArgosX report](https://getargosx.com/r/gdgedyrg) returned HTTP 200 with the expected page titles. These were link checks only.

### Isolated local browser session • production build, seed 42

- A 100-unit market buy filled 60 at ₹100.07 and 40 at ₹100.10. The explanation showed a ₹100.082 average, ₹0.07 spread cost and ₹0.012 depth cost. Five-tick impact changed from pending to ₹0.02 after Start.
- A ₹90 limit buy rested with 100 units unfilled. A ₹101 limit buy filled all 100 units at prices from ₹100.00 to ₹100.08.
- Liquidity drought, news shock and flash crash each showed STARTED. Metrics held steady while paused and changed on resume. Reset cleared the scenario, orders and selected explanation and repopulated the book.

### Automated checks on the merge

Python 3.14 passed 149 tests and five subtests, with one Starlette TestClient deprecation warning. Node 24.14.0 passed both frontend reducer tests. TypeScript checking and the Vite production build passed.

## Earlier results for PR #56

The remaining results cover merged revision `5704592`, including #49 and the #55 redesign.

## Regression results

| Check | Observed result |
| --- | --- |
| Backend on macOS arm64, Python 3.14 | 149 tests and five subtests passed. One Starlette TestClient warning about deprecated httpx integration. CI targets Python 3.12. |
| Frontend on Node 24 | Both reducer tests passed. TypeScript checking and the Vite production build passed. |
| Pause and speed regression from #49 | The merged WebSocket tests passed, including a queued RUNNING snapshot followed by PAUSED for two clients, and speed changes while paused. Live DOM checks also passed pause, resume and speed changes. |
| Deterministic execution | Two production-bundle rehearsals reproduced the seed-42 values below. The original text remained visible with narration disabled. |
| Replay mode | With ?demo=1 the ticket displayed “Check practice order”, confirmed the practice check, opened no market socket and kept simulation controls disabled. |

### Repeat the automated tests

From backend/ in the activated environment run `python -m pytest -q`. For the seed comparison alone use `python -m pytest -q tests/test_demo_journey.py`. From frontend/ run `node --experimental-strip-types --test tests/explanations.test.mjs` and `npm run build` (PowerShell can use `npm.cmd`). See [platform setup](../README.md#run-locally).

## Local end-to-end checks

The local production JavaScript bundle ran in a temporary jsdom and native canvas harness against Uvicorn on 127.0.0.1:18765. The Vite workspace was also started on 127.0.0.1:5173. The harness used actual REST calls and WebSocket messages. It does not verify browser layout, camera framing or audio.

1. **Overview** — verified the initial quote, chart pixel changes after trades and rows in Recent trades. Reset in Experiments restored the paused seed book.
2. **Trading** — bought 100 units at market. The order showed 60 at ₹100.07 and 40 at ₹100.10, average ₹100.082. The explanation displayed ₹0.07 spread cost and ₹0.012 depth cost. Impact changed from pending to ₹0.02 after five ticks.
3. **Experiments** — tested 0.5× and 2× speeds, Start, Pause, resume, Reset, Liquidity drought, News shock and Flash crash. All three STARTED events arrived. Checked the nine metric entries and verified duplicate prevention and error display with an intentionally failed local scenario request.
4. **Comparison** — at 0.5×, paused after the first impact and started Flash crash at tick 5. Bought 100 again at tick 10. At tick 15 the second order showed ₹0.3235 slippage, ₹0.2785 depth cost and ₹-1.14 impact. Selecting each order restored its own figures. Both timed runs passed. Human click timing can change the comparison.
5. **Other order paths** — after a reset, sold 100 then 650 while paused. The second order reported 150 unfilled. Reset, entered a buy limit at ₹95.00, cancelled it and confirmed CANCELLED. Closed the local socket, observed the reconnect warning and verified the selected cancelled order after reconnection. Reset cleared history.

## Shared deployment • read-only checks

The [Render site](https://financial-market-microstructure-simulator.onrender.com/), /health and /api/v1/market returned HTTP 200. Health returned ok and the market reported simulation mode. The deployed JavaScript and CSS matched the local build byte for byte. A TLS-verified /ws/market connection received a book_snapshot with nine bid and nine ask levels. The Python client used the certifi CA bundle after the system trust store failed certificate verification.

No orders, scenario triggers, session changes or resets were sent to Render. The deployment checks establish asset parity and initial connectivity only. The [ArgosX report](https://github.com/veen-does-code/Financial-Market-Microstructure-Simulator/issues/35#issuecomment-7658684843) covered the public surface only. No new scan or backend security assessment was performed.

## Limits of the earlier run

- The [demo video and presentation](DEMO.md) are now complete. Automated QA did not verify the recording or slides.
- The previous live Featherless check showed an accepted response beside the original. This pass tested deterministic fallback without a provider key. Provider availability remains variable.
- Native Windows setup, hosted CI status and post-fix ArgosX scores were not verified in this pass.
