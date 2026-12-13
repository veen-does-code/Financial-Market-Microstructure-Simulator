import type { Book, Level, Side } from "../types/market";
import MarketTerm from "./MarketTerm";
export default function OrderBook({
  book,
  onPrice,
}: {
  book?: Book;
  onPrice?: (price: string, side: Side) => void;
}) {
  const depth = (levels: Level[]) => {
    let total = 0;
    return levels
      .slice(0, 10)
      .map((l) => ({ ...l, total: (total += l.quantity) }));
  };
  const asks = depth(book?.asks ?? []),
    bids = depth(book?.bids ?? []),
    max = Math.max(1, asks.at(-1)?.total ?? 0, bids.at(-1)?.total ?? 0);
  const rows = (levels: ReturnType<typeof depth>, ask: boolean) =>
    (ask ? [...levels].reverse() : levels).map((l) => (
      <button
        type="button"
        key={l.price}
        onClick={() => onPrice?.(l.price, ask ? "BUY" : "SELL")}
        title={`Set ${ask ? "buy" : "sell"} limit at ${l.price}`}
        className="book-row"
      >
        <span
          className={"depth " + (ask ? "ask" : "bid")}
          style={{ width: `${(l.total / max) * 100}%` }}
        />
        <span className={ask ? "sell" : "buy"}>{l.price}</span>
        <span>{l.quantity}</span>
        <span className="muted">{l.total}</span>
      </button>
    ));
  return (
    <>
      <div className="book-label">
        <span>Price</span>
        <span><MarketTerm term="Size" /></span>
        <span><MarketTerm term="Total" /></span>
      </div>
      <div className="book-side">
        {rows(asks, true)}
        {!asks.length && <p className="empty">No asks</p>}
      </div>
      <div className="spread">
        <MarketTerm term="Spread" label="SPREAD" />
        <strong>{book?.spread ?? "—"}</strong>
      </div>
      <div className="book-side">
        {rows(bids, false)}
        {!bids.length && <p className="empty">No bids</p>}
      </div>
      <div className="panel-foot">
        Top 10 · shared depth scale · click price to set limit
      </div>
    </>
  );
}
