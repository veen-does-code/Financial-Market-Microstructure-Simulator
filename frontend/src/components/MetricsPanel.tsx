import MarketTerm, { type Term } from "./MarketTerm";

const metrics: [string, Term, string?][] = [
  ["mid", "Mid-price"],
  ["spread", "Spread", "Bid–ask spread"],
  ["spread_bps", "Spread (bps)"],
  ["depth_bid_top5", "Bid depth"],
  ["depth_ask_top5", "Ask depth"],
  ["imbalance", "Imbalance"],
  ["last_trade_price", "Last trade"],
  ["vwap_window", "VWAP", "VWAP · 50 ticks"],
  ["volume_window", "Volume", "Volume · 50 ticks"],
];

export default function MetricsPanel({ payload, definitionsOnly = false }: {
  payload?: Record<string, unknown>;
  definitionsOnly?: boolean;
}) {
  if (definitionsOnly) return <div className="metric-terms">
    {metrics.map(([key, term, label]) => <MarketTerm key={key} term={term} label={label} />)}
  </div>;
  return <div className="space-y-2 p-3 text-xs">
    {!payload && <p className="muted">Waiting for market metrics…</p>}
    {metrics.map(([key, term, label]) => {
      const value = payload?.[key] ?? (key === "vwap_window" ? payload?.vwap : null);
      return <div key={key} className="flex justify-between gap-2">
          <span className="muted"><MarketTerm term={term} label={label} /></span>
          <strong>{typeof value === "number" ? value.toLocaleString("en-IN", { maximumFractionDigits: 6 })
            : typeof value === "string" ? value : "—"}</strong>
      </div>;
    })}
  </div>;
}
