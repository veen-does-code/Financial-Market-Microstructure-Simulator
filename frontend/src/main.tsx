import InfoTooltip from "./components/InfoTooltip";
import MetricsPanel from "./components/MetricsPanel";
import ScenarioControls from "./components/ScenarioControls";
import FillExplanation from "./components/FillExplanation";

import {
  StrictMode,
  useEffect,
  useReducer,
  useState,
  type ReactNode,
} from "react";
import { createRoot } from "react-dom/client";

import "./style.css";
import PriceChart from "./charts/PriceChart";
import OrderBook from "./components/OrderBook";
import TradeTape from "./components/TradeTape";
import OrderTicket from "./components/OrderTicket";

import { connect } from "./services/socket";
import { replay } from "./services/fixtures";
import { fixtureMode, wsUrl, request } from "./services/api";
import { initial, reduce } from "./services/store";
import type { Connection, Side } from "./types/market";

function Panel({
  title,
  tag,
  info,
  children,
}: {
  title: string;
  tag?: string;
  info?: string;
  children: ReactNode;
}) {
  return (
    <section className="panel">
      <h2>
        {title}

        <span className="panel-heading-right">
          {tag && <small>{tag}</small>}
          {info && <InfoTooltip text={info} />}
        </span>
      </h2>

      {children}
    </section>
  );
}

function App() {
  const [state, dispatch] = useReducer(reduce, initial);

  const [status, S] = useState<Connection>(
    fixtureMode ? "fixture" : "connecting",
  );

  const [error, E] = useState("");

  const [selection, setSelection] = useState<{
    price: string;
    side: Side;
    key: number;
  }>();

  useEffect(
    () => (fixtureMode ? replay(dispatch) : connect(wsUrl, dispatch, S, E)),
    [],
  );

  // New order-selection functionality from main
  const selected = state.orders.find(
    (order) => order.order_id === state.selected,
  );

  // Refresh the selected order from the backend
  useEffect(() => {
    if (status !== "connected" || !state.selected) return;

    let active = true;
    const id = state.selected;

    request("/orders/" + encodeURIComponent(id), "GET")
      .then((order) => {
        if (
          active &&
          order.run_id === state.run &&
          order.order_id === id
        ) {
          dispatch({
            event: "refresh",
            payload: order,
            run_id: state.run,
          });
        }
      })
      .catch((err) => {
        if (active) E(String(err));
      });

    return () => {
      active = false;
    };
  }, [status, state.run, state.selected]);

  const last = state.trades.at(-1);
  const book = state.latest.book_snapshot;
  const metrics = state.latest.metrics_update;

  const value = (v: unknown) =>
    typeof v === "string" || typeof v === "number"
      ? String(v)
      : "—";

  return (
    <main className="shell">
      {/* Header */}
      <header className="top">
        <div className="brand">
          <div className="brand-icon">≋</div>

          <div>
            <div className="eyebrow">MARKET LAB / 01</div>
            <h1>Microstructure</h1>
          </div>
        </div>

        <div className="header-right">
          <span className="muted">Virtual exchange</span>

          <div role="status" className={"connection " + status}>
            <i />
            {status === "fixture"
              ? "Fixture replay"
              : status === "connected"
                ? "Live connection"
                : status}
          </div>
        </div>
      </header>

      {/* Subheader */}
      <div className="subhead">
        <div>
          <span className="eyebrow">
            EXCHANGE / OBSERVE & EXPERIMENT
          </span>
          <div role="heading" aria-level={2} className="page-title">Market terminal</div>
        </div>

        <span className="muted">
          Run: {state.run || "—"} · No real money
        </span>
      </div>

      {error && (
        <p role="alert" className="warning">
          {error}
        </p>
      )}

      {status === "reconnecting" && (
        <p className="warning">
          Disconnected — displayed data may be stale.
        </p>
      )}

      {/* Statistics cards with your information tooltips */}
      <div className="stats">
        {[
          [
            "Symbol",
            "DEMO",
            "Single simulated asset",
            "The identifier of the virtual financial asset being traded in this simulator.",
          ],
          [
            "Last trade",
            last?.price ?? book?.last_trade_price ?? "—",
            "Executed price",
            "The price at which the most recent trade was successfully executed.",
          ],
          [
            "Spread",
            book?.spread ?? "—",
            "Backend snapshot",
            "The difference between the lowest selling price (best ask) and the highest buying price (best bid). A smaller spread generally indicates better liquidity.",
          ],
          [
            "VWAP",
            value(metrics?.vwap),
            "Backend metric",
            "Volume Weighted Average Price. The average execution price weighted by the quantity traded.",
          ],
        ].map(([label, v, note, info]) => (
          <div className="stat" key={label}>
            <small>{label}</small>
            <InfoTooltip text={info} />
            <strong>{v}</strong>
            <span>{note}</span>
          </div>
        ))}
      </div>

      {/* Main dashboard */}
      <div className="dashboard">
        {/* Left column */}
        <div className="stack">
          <Panel
            title="Price action"
            tag="DEMO"
            info="Displays the simulated asset's price movements using candlestick or line charts. Volume bars show the quantity traded during each time interval."
          >
            <PriceChart
              key={state.run}
              trades={state.trades}
            />
          </Panel>

          <Panel
            title="My orders"
            tag={`${state.orders.length} orders`}
            info="Tracks your submitted buy and sell orders, including their execution status. Open and partially filled orders can be cancelled."
          >
            <div className="orders">
              {state.orders.length ? (
                state.orders.map((o) => (
                  <div key={o.order_id} className="order-row">
                    <button
                      aria-pressed={o.order_id === state.selected}
                      className={
                        o.order_id === state.selected
                          ? "text-teal-300"
                          : "muted"
                      }
                      onClick={() =>
                        dispatch({
                          event: "select",
                          id: o.order_id,
                        })
                      }
                    >
                      {o.order_id}
                    </button>

                    <span>
                      {o.side} {o.quantity}
                    </span>

                    <strong
                      className={
                        o.status === "FILLED"
                          ? "buy"
                          : o.status === "REJECTED"
                            ? "sell"
                            : "muted"
                      }
                    >
                      {o.status}
                    </strong>

                    {[
                      "ACCEPTED",
                      "PARTIALLY_FILLED",
                      "OPEN",
                    ].includes(o.status) && (
                      <button
                        disabled={status !== "connected"}
                        onClick={() =>
                          request(
                            "/orders/" +
                              encodeURIComponent(o.order_id),
                            "DELETE",
                          ).catch((e) => E(String(e)))
                        }
                      >
                        Cancel
                      </button>
                    )}
                  </div>
                ))
              ) : (
                <p className="empty">
                  No order updates yet. Submit an order when
                  connected.
                </p>
              )}
            </div>
          </Panel>

          <Panel
            title="Execution intelligence"
            tag="M5"
            info="Explains how your orders were executed, including available liquidity, execution prices and the factors affecting order fills."
          >
            <FillExplanation
              order={selected}
              connected={status === "connected"}
            />
          </Panel>
        </div>

        {/* Middle column */}
        <div className="stack">
          <Panel
            title="Order book"
            tag="L2"
            info="Displays outstanding buy and sell orders at different price levels. Green represents bids, red represents asks, and depth bars indicate available liquidity."
          >
            <OrderBook
              book={book}
              onPrice={(price, side) =>
                setSelection({
                  price,
                  side,
                  key: Date.now(),
                })
              }
            />
          </Panel>

          <Panel
            title="Trade tape"
            tag="Recent 30"
            info="Displays the 30 most recent executed trades, including their time, side, price and quantity."
          >
            <TradeTape trades={state.trades} />
          </Panel>
        </div>

        {/* Right column */}
        <div className="stack">
          <Panel
            title="Execute order"
            tag="SIM"
            info="Submit virtual buy or sell orders. Market orders execute against available liquidity, while limit orders execute only at your specified price or better. No real money is involved."
          >
            <OrderTicket
              key={state.run}
              onSubmitted={(order) =>
                dispatch({
                  event: "submitted",
                  run_id: order.run_id,
                  payload: order,
                })
              }
              enabled={fixtureMode || status === "connected"}
              selection={selection}
            />
          </Panel>

          <Panel
            title="Market experiments"
            tag="M5"
            info="Trigger simulated market events such as liquidity droughts, news shocks and flash crashes to observe their impact on prices, spreads and market depth."
          >
            <ScenarioControls
              key={state.run}
              enabled={status === "connected"}
              book={book}
              scenario={state.latest.scenario_update}
              onSimulation={(result) =>
                dispatch({
                  event: "simulation",
                  run_id: result.run_id,
                  payload: result,
                })
              }
            />
          </Panel>

          <Panel
            title="Market metrics"
            tag="M5"
            info="Displays live market statistics including bid-ask spread, volume-weighted average price, order book depth, imbalance and trading volume."
          >
            <MetricsPanel payload={metrics} />
          </Panel>
        </div>
      </div>

      {/* Footer */}
      <footer>
        MARKET LAB · Educational market simulator{" "}
        <span>
          Prices and executions are backend-authoritative.
        </span>
      </footer>
    </main>
  );
}

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <App />
  </StrictMode>,
);