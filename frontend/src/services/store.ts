import type { MarketEvent, Trade, Order, Payloads } from "../types/market";
export type State = {
  run: string;
  latest: Partial<Payloads>;
  trades: Trade[];
  orders: Order[];
};
export const initial: State = { run: "", latest: {}, trades: [], orders: [] };
export function reduce(state: State, e: MarketEvent): State {
  const s = e.run_id === state.run ? state : { ...initial, run: e.run_id };
  const next = { ...s, latest: { ...s.latest, [e.event]: e.payload } };
  if (
    e.event === "trade" &&
    !s.trades.some((t) => t.trade_id === e.payload.trade_id)
  )
    next.trades = [...s.trades, e.payload].slice(-10000);
  if (e.event === "order_update") {
    const order = e.payload;
    next.orders = [
      order,
      ...s.orders.filter((o) => o.order_id !== order.order_id),
    ];
  }
  return next;
}
