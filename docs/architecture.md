# Architecture

```
React Frontend  --REST-->  FastAPI  -->  Simulation Loop (agents, scenarios)
      ^                                         |
      | WebSocket                               v
 Broadcaster  <-----------------------  Matching Engine + Order Book
                                                |
                                                v
                                     Trades + Execution Trace
                                                |
                                                v
                                         Metrics Engine
                                                |
                                                v
                              Explanation: template (always) -> LLM rephrase (optional)
```

User orders enter the same `engine.submit()` as agent orders.

## Fixed decisions
- One process, one asyncio simulation task, single uvicorn worker.
- Engine is synchronous Python, no await inside, so no lock.
- Integer ticks internally, decimal strings in JSON.
- Trades execute at the resting order's price.
- Market-order remainder is cancelled, never rests.
- Cancel via dict order_id -> order with lazy deletion.
- Seed liquidity at reset; reference price falls back to last trade.
- Broadcast top 10 levels at 5-10 Hz; trades immediately.
- The LLM only rephrases; numbers come from code.
