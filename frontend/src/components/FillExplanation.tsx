import type { ExplainedOrder } from "../types/market";

const fields = [
  ["avg_fill_price", "Average price", "Quantity-weighted execution price"],
  ["reference_price", "Reference", "Midpoint at arrival, falling back to the last trade"],
  ["slippage_ticks", "Slippage", "Execution cost relative to the reference price"],
  ["spread_cost_ticks", "Spread cost", "Cost of crossing the spread"],
  ["depth_cost_ticks", "Depth cost", "Additional cost of consuming liquidity beyond the best quote"],
  ["impact_ticks_5", "Five-tick impact", "Signed market move from the reference after five simulation ticks"],
];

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
      {fields.map(([key, label, definition]) => <div key={key}>
        <dt className="muted underline decoration-dotted" title={definition} tabIndex={0}>{label}</dt>
        <dd>{detail.numbers[key] ?? (key === "impact_ticks_5" && detail.impact_status === "pending" ? "Pending" : "—")}</dd>
      </div>)}
    </dl>}
    {detail?.narrated && <aside className="border-l-2 border-teal-400 pl-3">
      <strong>Featherless AI · Plain language</strong><p>{detail.narrated}</p>
    </aside>}
  </div>;
}
