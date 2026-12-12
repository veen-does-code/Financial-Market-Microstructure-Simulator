import Landscape from "./components/Landscape";
import WorkspaceSearch, { destinations, type View } from "./components/WorkspaceSearch";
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

  const [view, setView] = useState<View>("Overview");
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

  function navigate(next: View) {
    setView(next);
    window.scrollTo(0, 0);
  }

  const page = destinations.find(item => item.name === view)!;
  const quotes = [
    ["Best bid", book?.bids[0]?.price, "Highest offer to buy"],
    ["Best ask", book?.asks[0]?.price, "Lowest offer to sell"],
    ["Spread", book?.spread, "Gap between bid and ask"],
    ["Average price", metrics?.vwap_window ?? metrics?.vwap, "Weighted by quantity traded"],
  ] as const;
  const price = last?.price ?? book?.last_trade_price;
  const chart = <Panel title="Price chart" tag="DEMO / INR">
    <PriceChart key={state.run} trades={state.trades} />
  </Panel>;
  const orderBook = (
          <Panel
            title="Order book"
            tag="Buy & sell offers"
            info="Displays outstanding buy and sell orders at different price levels. Green represents bids, red represents asks, and depth bars indicate available liquidity."
          >
            <OrderBook
              book={book}
              onPrice={(price, side) => {
                navigate("Trading");
                setSelection({
                  price,
                  side,
                  key: Date.now(),
                });
              }}
            />
          </Panel>

  );

  return (
    <main className="shell">
      <header className="top">
        <a className="brand" href="#overview" onClick={() => setView("Overview")}>
          <span className="mark" aria-hidden="true"><i/><i/><i/><i/></span>Market Lab
        </a>
        <nav aria-label="Workspace">
          {destinations.map(item => <button key={item.name}
            aria-current={view === item.name ? "page" : undefined}
            onClick={() => navigate(item.name)}>{item.name}</button>)}
        </nav>
        <WorkspaceSearch navigate={navigate} />
      </header>
      <section className="cover" id="overview">
        <Landscape />
        <div className="cover-copy">
          <p className="kicker"><span/> Virtual exchange</p>
          <h1>{page.title}<em>.</em></h1>
          <p>{view === "Overview" ? "Follow the price and see how buyers and sellers move a simulated market." :
            view === "Trading" ? "Place a virtual order, then see what filled and at what price." :
            "Change the pace or trigger a market event and watch prices respond."}</p>
        </div>
      </section>
      <div className="session-bar">
        <div role="status" className={"connection " + status}><i/>{fixtureMode ? "Demo replay" : status === "connected" ? "Connected" : status === "connecting" ? "Connecting…" : "Reconnecting…"}</div>
        <span>{fixtureMode ? "Sample trades" : book?.simulation_status?.toLowerCase() || "Market feed"}</span>
        {fixtureMode ? (import.meta.env.VITE_DATA_MODE !== "fixture" && <a href={location.pathname}>Open live workspace ↗</a>) :
          <a href="?demo=1">Explore demo replay ↗</a>}
      </div>
      {error && <p role="alert" className="warning">{error}</p>}
      {status === "reconnecting" && <p className="warning">Waiting for the exchange to reconnect. Displayed prices may be out of date.</p>}
      {view === "Overview" && <div className="workspace-grid">
        {chart}
        <Panel title="Market snapshot" tag="INR">
          <div className="quote"><small>Last traded price</small><strong>{price ? "₹" + price : "—"}</strong></div>
          <dl className="quotes">{quotes.map(([label, amount, info]) => <div key={label}>
            <dt>{label} <InfoTooltip text={info}/></dt><dd>{typeof amount === "string" || typeof amount === "number" ? amount : "—"}</dd>
          </div>)}</dl>
          <button className="primary-action" onClick={() => navigate("Trading")}>Open trading desk <span>↗</span></button>
        </Panel>
        {orderBook}
          <Panel
            title="Recent trades"
            tag="Recent 30"
            info="Displays the 30 most recent executed trades, including their time, side, price and quantity."
          >
            <TradeTape trades={state.trades} />
          </Panel>
      </div>}
      <div hidden={view !== "Trading"}>
        <div className="workspace-grid trade-grid">
          <div className="stack">
          <Panel
            title="Place an order"
            tag="DEMO"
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
                          ? "selected-order"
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
            title="Order explanation"
            info="Explains how your orders were executed, including available liquidity, execution prices and the factors affecting order fills."
          >
            <FillExplanation
              order={selected}
              connected={status === "connected"}
            />
          </Panel>
          </div>
          {orderBook}
        </div>
      </div>
      <div hidden={view !== "Experiments"}>
        <div className="workspace-grid">
          <div className="stack">
            {view === "Experiments" && chart}
          </div>
          <div className="stack">
          <Panel
            title="Simulation controls"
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
            info="Displays live market statistics including bid-ask spread, volume-weighted average price, order book depth, imbalance and trading volume."
          >
            <MetricsPanel payload={metrics} />
          </Panel>
          </div>
        </div>
      </div>
      <footer><strong>Market Lab</strong><span>Educational exchange · Virtual funds only</span></footer>
    </main>
  );
}

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <App />
  </StrictMode>,
);