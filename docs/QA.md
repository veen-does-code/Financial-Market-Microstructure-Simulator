# Market Lab release QA • 13 December 2026

## PR #58 • local checks before merge

On 13 December 2026, [PR #58](https://github.com/veen-does-code/Financial-Market-Microstructure-Simulator/pull/58) was open and `origin/main` was at `b136a09`. **Keep #39 open.** The following results apply to `6183578` on `feature/anish`.

- Python 3.14 passed 149 tests and five subtests, with one Starlette TestClient deprecation warning. The seed-42 API test repeated the normal and flash-crash buys twice, checking fills, explanations, five-tick impact and reset.
- Node 24.14.0 passed both reducer tests. TypeScript checking and the Vite production build passed.

### Final Render walkthrough • not run

After confirming the merge and deployment, record the deployed revision and observed results for each step.

1. Open the root URL without query parameters and check for a populated demo chart, book and sample trades.
2. Select **Open live workspace**, confirm connectivity and refresh to check that live mode persists.
3. Submit a 100-unit market buy and compare the order ID, quantity and average price with the fills.
4. Inspect the explanation and verify that pending impact resolves after five ticks.
5. Trigger liquidity drought, news shock and flash crash separately and check each scenario's status and market response.
6. Reset and verify that orders, the selected explanation and active scenario clear and the book repopulates.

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
