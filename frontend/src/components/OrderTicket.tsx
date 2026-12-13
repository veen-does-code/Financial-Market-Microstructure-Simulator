import { useState, useEffect, useRef } from "react";
import type { Side, OrderRequest, ExplainedOrder } from "../types/market";
import { fixtureMode, submitOrder } from "../services/api";
import { validLimitPrice } from "../services/orderDrafts";
import MarketTerm from "./MarketTerm";

export type TicketSelection = { price: string; side: Side } | { draft: OrderRequest };

export default function OrderTicket({
  enabled,
  selection,
  onSubmitted,
  onSave,
}: {
  enabled: boolean;
  selection?: TicketSelection;
  onSubmitted: (order: ExplainedOrder & { run_id: string }) => void;
  onSave: (order: OrderRequest) => void;
}) {
  const [side, S] = useState<Side>("BUY"),
    [type, T] = useState<OrderRequest["type"]>("MARKET"),
    [qty, Q] = useState("100"),
    [price, P] = useState("100.00"),
    [message, M] = useState(""),
    [busy, B] = useState(false);
  const quantityInput = useRef<HTMLInputElement>(null);
  useEffect(() => {
    if (!selection) return;
    if ("draft" in selection) {
      const { draft } = selection;
      S(draft.side);
      T(draft.type);
      Q(String(draft.quantity));
      if (draft.limit_price) P(draft.limit_price);
      M("Draft loaded. Review the ticket before submitting.");
    } else {
      P(selection.price);
      S(selection.side);
      T("LIMIT");
      M("");
    }
    quantityInput.current?.focus();
  }, [selection]);
  return (
    <form
      className="space-y-3 p-3"
      onSubmit={async (e) => {
        e.preventDefault();
        const saving = (e.nativeEvent as SubmitEvent).submitter?.getAttribute("value") === "save";
        if (busy || (!saving && !enabled)) return;
        const quantity = Number(qty);
        if (
          !Number.isSafeInteger(quantity) ||
          quantity <= 0 ||
          (type === "LIMIT" &&
            !validLimitPrice(price))
        ) {
          M("Enter a positive whole quantity and a positive limit price in ₹0.01 increments.");
          return;
        }
        const order: OrderRequest = {
          symbol: "DEMO",
          side,
          type,
          quantity,
          ...(type === "LIMIT" ? { limit_price: price } : {}),
        };
        if (saving) {
          try {
            onSave(order);
            M("Draft saved in this browser.");
          } catch {
            M("Couldn’t save the draft. Check browser storage and try again.");
          }
          return;
        }
        if (fixtureMode) {
          M(
            "Demo order checked. Open the live workspace to execute a trade.",
          );
          return;
        }
        B(true);
        M("Submitting…");
        try {
          const result = await submitOrder(order);
          onSubmitted(result);
          M("Order received. See your order explanation below.");
        } catch (err) {
          M(String(err));
        } finally {
          B(false);
        }
      }}
    >
      <div className="grid grid-cols-2 gap-2">
        {(["BUY", "SELL"] as const).map((s) => (
          <button
            type="button"
            key={s}
            aria-pressed={s === side}
            onClick={() => S(s)}
            className={
              s === side
                ? s === "BUY"
                  ? "order-buy"
                  : "order-sell"
                : "bg-slate-800"
            }
          >
            {s}
          </button>
        ))}
      </div>
      <label>
        Order type
        <select
          value={type}
          onChange={(e) => T(e.target.value as OrderRequest["type"])}
        >
          <option>MARKET</option>
          <option>LIMIT</option>
        </select>
      </label>
      <div className="ticket-note">
        {type === "MARKET"
          ? <>A <MarketTerm term="Market order" label="market order" /> trades at the best available prices.</>
          : <>A <MarketTerm term="Limit order" label="limit order" /> trades at your limit price or better.</>}
      </div>
      <label>
        Quantity
        <input
          ref={quantityInput}
          type="number"
          min="1"
          step="1"
          required
          value={qty}
          onChange={(e) => Q(e.target.value)}
        />
      </label>
      <div className="seg">
        {[10, 50, 100, 250].map((n) => (
          <button
            type="button"
            key={n}
            aria-pressed={qty === String(n)}
            onClick={() => Q(String(n))}
          >
            {n}
          </button>
        ))}
      </div>
      {type === "LIMIT" && (
        <label>
          Limit price
          <input
            inputMode="decimal"
            required
            value={price}
            onChange={(e) => P(e.target.value)}
          />
        </label>
      )}
      <button
        disabled={!enabled || busy}
        className={`w-full ${side === "BUY" ? "order-buy" : "order-sell"}`}
      >
        {busy ? "Submitting…" : fixtureMode ? "Check practice order" : `${side === "BUY" ? "Buy" : "Sell"} DEMO`}
      </button>
      <button type="submit" value="save" disabled={busy} className="w-full bg-slate-800">Save draft</button>
      <p role="status" className="text-xs break-words muted">
        {message || (fixtureMode ? "Replay mode lets you check a practice order." : !enabled ? "Orders open when the exchange connects." : "Virtual funds only.")}
      </p>
    </form>
  );
}
