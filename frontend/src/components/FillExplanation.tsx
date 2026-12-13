import type { ExplainedOrder } from "../types/market";
import MarketTerm from "./MarketTerm";

const fields = [
  ["avg_fill_price", "Average fill price"],
  ["reference_price", "Reference"],
  ["slippage_ticks", "Slippage"],
  ["spread_cost_ticks", "Spread cost"],
  ["depth_cost_ticks", "Depth cost"],
  ["impact_ticks_5", "Five-tick impact"],
] as const;

export default function FillExplanation({ order, connected }: {
  order?: ExplainedOrder;
  connected: boolean;
}) {
  if (!order) return <p className="empty">Submit or select an order to see its execution.</p>;
  const detail = order.fill_explanation;
  const text = detail?.text || order.explanation;
  return <div className="space-y-3 p-3 text-sm" aria-live="polite">
    <div className="flex justify-between">
      <strong>{order.order_id}</strong>
      <span className="muted">{connected ? order.status : "Offline · last received"}</span>
    </div>
    <p>Requested {order.quantity} · Filled {order.filled_quantity ?? "—"} · Unfilled {order.remaining_quantity ?? "—"}</p>
    {!!order.fills?.length && <ol className="flex flex-wrap gap-2" aria-label="Recorded fills">
      {order.fills.map(fill => <li className="rounded bg-slate-800 px-2 py-1" key={fill.trade_id}>
        {fill.quantity} at ₹{fill.price}
      </li>)}
    </ol>}
    <p className="muted">Execution at submission</p>
    <p className="leading-relaxed">{text || (connected ? "Waiting for explanation…" : "Explanation unavailable")}</p>
    {detail && <dl className="grid grid-cols-2 gap-3">
      {fields.map(([key, term]) => <div key={key}>
        <dt className="muted"><MarketTerm term={term} /></dt>
        <dd>{detail.numbers[key] ?? (key === "impact_ticks_5" && detail.impact_status === "pending" ? "Pending" : "—")}</dd>
      </div>)}
    </dl>}
    {detail?.narrated && <aside className="border-l-2 narration pl-3">
      <strong>Featherless AI · Plain language</strong><p>{detail.narrated}</p>
    </aside>}
  </div>;
}
