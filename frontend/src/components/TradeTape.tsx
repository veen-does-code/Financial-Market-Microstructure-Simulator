import type { Trade } from "../types/market";
export default function TradeTape({ trades }: { trades: Trade[] }) {
  return (
    <div className="tape" tabIndex={0} role="region" aria-label="Recent trades (scrollable)">
      <table>
        <thead>
          <tr>
            <th>Time</th>
            <th>Side</th>
            <th>Price</th>
            <th>Size</th>
          </tr>
        </thead>
        <tbody>
          {trades
            .slice(-30)
            .reverse()
            .map((t, i) => (
              <tr key={t.trade_id} className={i === 0 ? "new-trade" : ""}>
                <td>{new Date(t.timestamp).toLocaleTimeString()}</td>
                <td
                  className={
                    t.side === "BUY"
                      ? "buy"
                      : t.side === "SELL"
                        ? "sell"
                        : "muted"
                  }
                >
                  {t.side ?? "—"}
                </td>
                <td>{t.price}</td>
                <td>{t.quantity}</td>
              </tr>
            ))}
        </tbody>
      </table>
      {!trades.length && <p className="empty">No trades yet.</p>}
    </div>
  );
}
