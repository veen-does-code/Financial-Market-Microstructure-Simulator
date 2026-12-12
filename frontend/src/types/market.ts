export type Side = "BUY" | "SELL";
export type OrderRequest = {
  symbol: string;
  side: Side;
  type: "MARKET" | "LIMIT";
  quantity: number;
  limit_price?: string;
};
export type Level = { price: string; quantity: number };
export type Book = {
  bids: Level[];
  asks: Level[];
  spread?: string | null;
  simulation_status?: "PAUSED" | "RUNNING";
  last_trade_price?: string | null;
  speed?: number;
};
export type Trade = {
  trade_id: string;
  price: string;
  quantity: number;
  side?: Side;
  timestamp: string;
};
export type Order = OrderRequest & {
  order_id: string;
  status: string;
  filled_quantity?: number;
};
export type Payloads = {
  book_snapshot: Book;
  trade: Trade;
  order_update: Order;
  metrics_update: Record<string, unknown>;
  scenario_update: Record<string, unknown>;
  fill_explanation: Record<string, unknown>;
};
export type MarketEvent = {
  [K in keyof Payloads]: {
    event: K;
    timestamp: string;
    run_id: string;
    payload: Payloads[K];
  };
}[keyof Payloads];
export type Connection =
  "fixture" | "connecting" | "connected" | "reconnecting";
