const metrics = [
  ["mid", "Mid-price", "Midpoint of the best bid and ask"],
  ["spread", "Bid–ask spread", "Best ask minus best bid"],
  ["spread_bps", "Spread (bps)", "Spread relative to the midpoint in basis points"],
  ["depth_bid_top5", "Bid depth", "Units bid across the top five levels"],
  ["depth_ask_top5", "Ask depth", "Units offered across the top five levels"],
  ["imbalance", "Imbalance", "Top-five bid minus ask depth relative to total depth"],
  ["last_trade_price", "Last trade", "Price of the latest execution"],
  ["vwap_window", "VWAP · 50 ticks", "Quantity-weighted average traded price over the last 50 simulation ticks"],
  ["volume_window", "Volume · 50 ticks", "Units traded over the last 50 simulation ticks"],
];

export default function MetricsPanel({ payload }: { payload?: Record<string, unknown> }) {
  return <div className="space-y-2 p-3 text-xs">
    {!payload && <p className="muted">Waiting for market metrics…</p>}
    {metrics.map(([key, label, definition]) => {
      const value = payload?.[key] ?? (key === "vwap_window" ? payload?.vwap : null);
      return <details key={key}>
        <summary className="flex cursor-pointer justify-between gap-2" title={definition}>
          <span className="muted underline decoration-dotted">{label}</span>
          <strong>{typeof value === "number" ? value.toLocaleString("en-IN", { maximumFractionDigits: 6 })
            : typeof value === "string" ? value : "—"}</strong>
        </summary>
        <p className="muted py-1">{definition}</p>
      </details>;
    })}
  </div>;
}
