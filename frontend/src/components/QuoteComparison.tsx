import { useState } from "react";
import type { Book } from "../types/market";
import MarketTerm from "./MarketTerm";

export default function QuoteComparison({ book, price, available }: {
  book?: Book;
  price?: string | null;
  available: boolean;
}) {
  const quotes = [
    { label: "Best bid", value: book?.bids[0]?.price },
    { label: "Best ask", value: book?.asks[0]?.price },
    { label: "Spread", value: book?.spread },
    { label: "Last trade", value: price },
  ] as const;
  const [saved, setSaved] = useState<{ time: string; quotes: typeof quotes }>();
  return <div className="comparison">
    <div className="comparison-tools">
      <button className="bg-slate-800" disabled={!available || !quotes.some(q => q.value != null)}
        onClick={() => setSaved({ time: new Date().toLocaleTimeString(), quotes })}>
        {saved ? "Replace snapshot" : "Save snapshot"}
      </button>
      <span role="status" className="muted">{saved ? "Saved at " + saved.time : "Save these quotes to compare them as the market moves."}</span>
    </div>
    <table>
      <thead><tr><th scope="col">Quote (₹)</th><th scope="col">Saved</th><th scope="col">Latest</th></tr></thead>
      <tbody>{quotes.map((quote, i) => <tr key={quote.label}>
        <th scope="row"><MarketTerm term={quote.label} /></th><td>{saved?.quotes[i].value ?? "—"}</td><td>{quote.value ?? "—"}</td>
      </tr>)}</tbody>
    </table>
  </div>;
}
