# Team 900 LPA • HackOdisha 6.0

[Launch Market Lab](https://financial-market-microstructure-simulator.onrender.com/) · [View the sample replay](https://financial-market-microstructure-simulator.onrender.com/?demo=1)

In **Overview**, compare the best ask with the volume available at that price. In **Trading**, submit a simulated order and select its ID to inspect the fills. In **Experiments**, change market conditions and explore the metrics. The live market is shared. Use the [local demonstration](DEMO.md) for a reproducible comparison.

## Why the quoted price differs from the fill

A quote shows the best available price for a limited quantity. It cannot tell a learner how much a larger order will cost. Our simulator lets a learner place a virtual order against real resting orders in a simulated book, replay the fills and repeat the experiment under a market shock.

In the seed-42 replay, a 100-unit market buy takes 60 at ₹100.07 and 40 at ₹100.10. The average is ₹100.082 against an arrival reference of ₹100.00. Each unit costs ₹0.07 to cross the spread and another ₹0.012 for depth. Five ticks later the signed change is ₹0.02. The simulator records the trades before generating any explanation.

## Architecture

```mermaid
flowchart LR
    UI[React dashboard] -->|REST| API[FastAPI runtime]
    API --> Sim[Seeded simulation]
    Agents[Agents and scenarios] --> Sim
    Sim --> Engine[Price-time matching and book]
    Engine --> Trace[Trades and execution trace]
    Trace --> Metrics[Order and market metrics]
    Sim -->|Five simulation ticks| Metrics
    Metrics --> Explain[Deterministic explanation]
    Trace --> Explain
    Explain --> API
    Explain -->|Optional summary| AI[Featherless]
    AI --> Validate[Sentence and value checks]
    Validate -->|Accepted wording only| WS[WebSocket broadcaster]
    API --> WS
    WS --> UI
```

M1 built the synchronous Python matching engine and per-fill trace. M2 implemented seeded agents, market metrics, scenario dynamics and five-tick impact. M3 connected FastAPI, Pydantic and a single-worker WebSocket broadcast loop. M4 built the React, TypeScript, Vite and Tailwind terminal with Lightweight Charts. M5 added deterministic explanations, live execution and metric panels, experiment controls, optional narration, QA and the demo.

## What the learner can test

Watch book depth and trades, place market or limit orders, cancel resting orders, or change simulation speed. Select the order ID to inspect the original execution alongside cumulative fills. Partial executions show unfilled quantity. Impact stays pending until the simulation advances. A measured zero and an unavailable value have different displays.

Liquidity drought, news shock and flash crash change the market through simulation rules. In the [controlled replay](DEMO.md), the same buy five ticks into the crash has ₹0.3235 slippage per unit, including ₹0.2785 of depth cost. Its signed five-tick impact is ₹-1.14. This comparison depends on the seed and exact submission ticks.

## Sponsor evidence and verification

Featherless AI can simplify the settled text using Qwen/Qwen2.5-7B-Instruct. The application accepts only specified sentence substitutions with their original measurements. It retains the deterministic text on timeout, unsupported claims or changed numbers. A live response passed the unchanged validator and appeared beside the original in the React panel. For the seed-42 buy, it described ₹0.07 as the cost of crossing the spread and ₹0.012 as the additional cost from book depth. The provider also returned a rate limit, a timeout and an unchanged paragraph during diagnostics. The demo works without narration.

Graphify indexed the repository's `main` branch (686 nodes, 1 of 1 repositories, 100% success; see [the overview screenshot](assets/graphify-overview.png)). Voice entry remains outside the demonstrated feature set.

### ArgosX public-surface assessment

The [repository owner reported these results](https://github.com/veen-does-code/Financial-Market-Microstructure-Simulator/issues/35#issuecomment-7658684843) for the live site on **13 December 2026**. The backend was outside the scope of this assessment.

| Measure | Score |
| --- | ---: |
| VibeScore | 82/100 |
| Security | 72/100 |
| UX | 85/100 |
| Accessibility | 89/100 |
| Performance | 100/100 |

[PR #56](https://github.com/veen-does-code/Financial-Market-Microstructure-Simulator/pull/56) addressed the reported findings. These scores describe the original scan. A fresh scan of the updated deployment is recommended.

### Release checks

[QA](QA.md) records 149 passing backend tests, two frontend reducer tests and a successful production build. Local React DOM checks exercised simulated orders, socket updates, chart changes, scenario controls and reconnect. Read-only deployment checks verified the public page, asset parity, health, market state and initial WebSocket snapshot. Two automated seed-42 rehearsals passed using the built frontend, a DOM harness and the live API. Manual browser presentation and recording remain outstanding.

## Limits and next steps

The demo uses one shared in-memory asset and a single server worker. A reset clears history. The execution explanation covers the incoming order at submission. Later resting fills are recorded separately. Future work includes maker-side explanations, persistent session replay, stronger client isolation and live-provider validation under event conditions.
