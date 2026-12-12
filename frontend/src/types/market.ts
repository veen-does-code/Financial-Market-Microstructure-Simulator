export type Side = 'BUY'|'SELL';
export type OrderRequest = {symbol:string;side:Side;type:'MARKET'|'LIMIT';quantity:number;limit_price?:string};
export type Level = {price:string;quantity:number};
export type Book = {simulation_status?: string; speed?: number; mode?: string;bids:Level[];asks:Level[];spread?:string|null;last_trade_price?:string|null};
export type Trade = {trade_id:string;price:string;quantity:number;side?:Side;timestamp:string};
export type Order = OrderRequest & {order_id:string;status:string;filled_quantity?:number};
export type Payloads = {book_snapshot:Book;trade:Trade;order_update:ExplainedOrder;metrics_update:Record<string,unknown>;scenario_update:Record<string,unknown>;fill_explanation:Record<string,unknown>};
export type MarketEvent = {[K in keyof Payloads]:{event:K;timestamp:string;run_id:string;payload:Payloads[K]}}[keyof Payloads];
export type Connection = 'fixture'|'connecting'|'connected'|'reconnecting';

export type FillDetail = {
  order_id: string;
  text: string;
  numbers: Record<string, string>;
  narrated?: string | null;
  impact_status: "pending" | "available" | "unavailable";
};

export type ExplainedOrder = Order & {
  explanation?: string | null;
  fill_explanation?: FillDetail | null;
  remaining_quantity?: number;
  fills?: { trade_id: string; price: string; quantity: number }[];
};
