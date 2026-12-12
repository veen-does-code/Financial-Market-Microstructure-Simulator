# Market Lab — M4 frontend
Node 22.12+ recommended. Run `npm install`, then `npm run dev`. `npm run build` checks types and builds. Default mode is a clearly labeled scripted fixture replay; order submission validates and previews JSON only, never fabricates fills.

## M3 integration
Copy `.env.example` to `.env.local`, set `VITE_DATA_MODE=backend`, restart Vite. Default proxy targets localhost:8000. For a remote stub or real backend set VITE_API_URL and VITE_WS_URL (use HTTPS/WSS for deployment); M3 must configure CORS. Same code for both servers. No automatic fallback to fake data. Confirm payload field names in `src/types/market.ts` and `src/services/socket.ts` against M3's fixture before integration. The documents freeze envelope and event names, not exact payload keys. Assumptions: book levels are objects sorted best-first, trade_id/order_id are strings, timestamps ISO, limit_price is decimal string, order updates are user-only and complete, spread is optional backend field. Full initial snapshot is assumed to be book_snapshot; additional snapshot history/order recovery requires M3 agreement. Reconnect does not guarantee replay of missed trades or orders. Same-second chart points show the last trade for that second. Depth sums are presentation-only, not authoritative metrics. M5 owns the three placeholder panels. No matching or fill calculations here.

## Manual acceptance checklist
- Fixture mode: chart updates, asks above bids, cumulative bars increase away from best price; tape newest first.
- Ticket: switch buy/sell and market/limit; reject invalid quantity or price; valid fixture submission previews payload.
- Backend: verify first snapshot, trade and order events; disconnect server, see reconnecting and disabled ticket; restart and verify updates resume.
- Change run_id: old trades and orders clear. Duplicate trade IDs do not append.
- Verify M3 order response, cancel, user-only order stream and reconnect recovery before demo.
