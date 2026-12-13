import type { MarketEvent, Trade, ExplainedOrder, Payloads, FillDetail } from "../types/market";

export type State = {
  run: string;
  latest: Partial<Payloads>;
  trades: Trade[];
  orders: ExplainedOrder[];
  selected?: string;
  lastTradePrice?: string;
};
export const initial: State = { run: "", latest: {}, trades: [], orders: [] };
type Action = MarketEvent
  | {event: "simulation"; run_id: string; payload: {status: string; speed: number}} | { event: "select"; id: string }
  | { event: "submitted" | "refresh"; run_id: string; payload: ExplainedOrder };

export function reduce(state: State, e: Action): State {
  if (e.event === "select") return { ...state, selected: e.id };
  if (state.run && state.run !== e.run_id && e.event !== "book_snapshot") return state;
  const s = e.run_id === state.run ? state : { ...initial, run: e.run_id };
  if (e.event === "simulation") {
    const book = s.latest.book_snapshot;
    if (!book) return s;
    return { ...s, latest: { ...s.latest, book_snapshot: {
      ...book, simulation_status: e.payload.status, speed: e.payload.speed,
    } } };
  }
  if (e.event === "submitted" || e.event === "refresh") {
    const id = e.payload.order_id;
    const current = s.orders.find(o => o.order_id === id);
    // A delayed POST/GET must never undo a later socket fill or settlement.
    if (e.event === "submitted" && current) return { ...s, selected: id };
    if (current && ((current.filled_quantity ?? 0) > (e.payload.filled_quantity ?? 0)
      || (current.fill_explanation?.impact_status === "available" && e.payload.fill_explanation?.impact_status !== "available")
      || (current.status === "CANCELLED" && e.payload.status !== "CANCELLED")
      || (current.fill_explanation?.narrated && !e.payload.fill_explanation?.narrated))) return s;
    return { ...s, selected: id, orders: [e.payload, ...s.orders.filter(o => o.order_id !== id)] };
  }
  const next = { ...s, latest: { ...s.latest, [e.event]: e.payload } };
  if (e.event === "book_snapshot" && e.payload.last_trade_price != null)
    next.lastTradePrice = e.payload.last_trade_price;
  if (e.event === "trade" && !s.trades.some(t => t.trade_id === e.payload.trade_id)) {
    next.lastTradePrice = e.payload.price;
    next.trades = [...s.trades, e.payload].slice(-10000);
  }
  if (e.event === "order_update") {
    const order = e.payload;
    next.orders = [order, ...s.orders.filter(o => o.order_id !== order.order_id)];
    next.selected ??= order.order_id;
  }
  if (e.event === "fill_explanation") {
    const payload = e.payload;
    const text = payload.text ?? payload.deterministic_text;
    if (typeof text !== "string") return s;
    next.orders = s.orders.map(o => {
      if (o.order_id !== payload.order_id) return o;
      const detail: FillDetail = {
        order_id: o.order_id, text,
        numbers: (payload.numbers ?? {}) as Record<string, string>,
        impact_status: payload.impact_status === "pending" || payload.impact_status === "available"
          ? payload.impact_status : "unavailable",
        narrated: typeof payload.narrated === "string" ? payload.narrated : null,
      };
      return { ...o, explanation: text, fill_explanation: detail };
    });
  }
  return next;
}
