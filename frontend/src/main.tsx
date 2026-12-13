import Landscape from "./components/Landscape";
import WorkspaceSearch, { destinations, type View } from "./components/WorkspaceSearch";
import InfoTooltip from "./components/InfoTooltip";
import MarketTerm from "./components/MarketTerm";
import MetricsPanel from "./components/MetricsPanel";
import ScenarioControls from "./components/ScenarioControls";
import FillExplanation from "./components/FillExplanation";

import {
  StrictMode,
  useEffect,
  useReducer,
  useRef,
  useState,
  type ReactNode,
} from "react";
import { createRoot } from "react-dom/client";

import "./style.css";
import PriceChart from "./charts/PriceChart";
import OrderBook from "./components/OrderBook";
import TradeTape from "./components/TradeTape";
import OrderTicket, { type TicketSelection } from "./components/OrderTicket";
import QuoteComparison from "./components/QuoteComparison";

import { connect } from "./services/socket";
import { replay } from "./services/fixtures";
import { canSwitchReplay, fixtureMode, wsUrl, request } from "./services/api";
import { initial, reduce } from "./services/store";
import { draftKey, readDrafts, updateDrafts } from "./services/orderDrafts";
import type { Connection, OrderRequest } from "./types/market";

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
        {info ? <InfoTooltip label={title} text={info} /> : title}

        <span className="panel-heading-right">
          {tag && <small>{tag}</small>}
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

  const [view, setView] = useState<View>(viewFromAddress);
  const [replayPaused, setReplayPaused] = useState(false);
  const pauseReplay = useRef(false);
  const [error, E] = useState("");

  const [selection, setSelection] = useState<{ run: string; ticket: TicketSelection }>();
  const [drafts, setDrafts] = useState<OrderRequest[]>([]);
  const [draftNotice, setDraftNotice] = useState("");

  useEffect(() => {
    function syncDrafts() {
      try {
        setDrafts(readDrafts());
      } catch {
        setDraftNotice("Saved drafts are unavailable in this browser.");
      }
    }
    syncDrafts();
    window.addEventListener("storage", syncDrafts);
    return () => window.removeEventListener("storage", syncDrafts);
  }, []);

  useEffect(
    () => (fixtureMode ? replay(dispatch, () => pauseReplay.current) : connect(wsUrl, dispatch, S, E)),
    [],
  );

  useEffect(() => {
    function followAddress() {
      setView(viewFromAddress());
      window.scrollTo(0, 0);
    }
    window.addEventListener("hashchange", followAddress);
    return () => window.removeEventListener("hashchange", followAddress);
  }, []);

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
    const hash = "#" + next.toLowerCase();
    if (location.hash !== hash) window.location.hash = hash;
    setView(next);
    window.scrollTo(0, 0);
  }

  const page = destinations.find(item => item.name === view)!;
  const quotes = [
    ["Best bid", book?.bids[0]?.price, "Best bid"],
    ["Best ask", book?.asks[0]?.price, "Best ask"],
    ["Spread", book?.spread, "Spread"],
    ...(fixtureMode ? [] : [["Average price", metrics?.vwap_window ?? metrics?.vwap, "VWAP"] as const]),
  ] as const;
  const price = state.lastTradePrice;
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
                setSelection({ run: state.run, ticket: { price, side } });
              }}
            />
          </Panel>

  );

  return (
    <main className="shell">
      <header className="top">
        <a className="brand" href="#overview" onClick={() => window.scrollTo(0, 0)}>
          <span className="mark" aria-hidden="true"><i/><i/><i/><i/></span>Market Lab
        </a>
        <nav aria-label="Workspace">
          {destinations.map(item => <button key={item.name}
            aria-current={view === item.name ? "page" : undefined}
            onClick={() => navigate(item.name)}>{item.name}</button>)}
        </nav>
        <WorkspaceSearch navigate={navigate} />
      </header>
      <section className="cover">
        <Landscape />
        <div className="cover-copy">
          <p className="kicker"><span/> Virtual exchange</p>
          <h1>{page.title}<em>.</em></h1>
          <p>{view === "Overview" ? "Follow the price and see how buyers and sellers move a simulated market." :
            view === "Trading" ? "Place a virtual order, then see what filled and at what price." :
            fixtureMode ? "Pause the replay and compare a saved quote with the next trades." :
            "Change the pace or trigger a market event and watch prices respond."}</p>
        </div>
      </section>
      <div className="session-bar">
        <div role="status" className={"connection " + status}><i/>{fixtureMode ? "Demo replay" : status === "connected" ? "Connected" : status === "connecting" ? "Connecting…" : "Reconnecting…"}</div>
        <span>{fixtureMode ? (replayPaused ? "Replay paused" : "Sample trades") : book?.simulation_status?.toLowerCase() || "Market feed"}</span>
        {canSwitchReplay && (fixtureMode ? <a href={location.pathname + location.hash}>Open live workspace ↗</a> :
          <a href={"?demo=1" + location.hash}>Explore demo replay ↗</a>)}
      </div>
      {error && <p role="alert" className="warning">{error}</p>}
      {status === "reconnecting" && <p className="warning">Waiting for the exchange to reconnect. Displayed prices may be out of date.</p>}
      {view === "Overview" && <div className="workspace-grid">
        {chart}
        <Panel title="Market snapshot" tag="INR">
          <div className="quote"><small><MarketTerm term="Last trade" label="Last traded price" /></small><strong>{price ? "₹" + price : "—"}</strong></div>
          <dl className="quotes">{quotes.map(([label, amount, term]) => <div key={label}>
            <dt><MarketTerm term={term} label={label} /></dt><dd>{typeof amount === "string" || typeof amount === "number" ? amount : "—"}</dd>
          </div>)}{fixtureMode && <div><dt>Last trade size</dt><dd>{last?.quantity ?? "—"}</dd></div>}</dl>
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
              selection={selection?.run === state.run ? selection.ticket : undefined}
              onSave={order => {
                setDrafts(updateDrafts(order, "save"));
                setDraftNotice("");
              }}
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
                  {fixtureMode ? "Practice orders can be saved as drafts. Executed orders appear here in the live workspace." :
                    "Your orders will appear here after you submit one."}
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
          <div className="stack">
            {orderBook}
            <Panel title="Saved drafts" tag={String(drafts.length)}>
              {drafts.length ? <ul className="draft-list">{drafts.map(draft => {
                const description = `${draft.side === "BUY" ? "Buy" : "Sell"} ${draft.quantity} DEMO`;
                const terms = draft.type === "LIMIT" ? "Limit at ₹" + draft.limit_price : "Market order";
                return <li key={draftKey(draft)}>
                  <div><strong>{description}</strong><small>{terms}</small></div>
                  <button className="bg-slate-800" aria-label={`Load ${description}, ${terms}`}
                    onClick={() => setSelection({ run: state.run, ticket: { draft } })}>Load</button>
                  <button aria-label={`Remove ${description}, ${terms}`} onClick={() => {
                    try {
                      setDrafts(updateDrafts(draft, "remove"));
                      setDraftNotice("Draft removed.");
                    } catch {
                      setDraftNotice("Couldn’t remove the draft. Check browser storage and try again.");
                    }
                  }}>Remove</button>
                </li>;
              })}</ul> : <p className="empty">Choose a side, type, and quantity in the ticket, then select Save draft to reuse it here.</p>}
              {draftNotice && <p className="panel-foot" role="status">{draftNotice}</p>}
            </Panel>
          </div>
        </div>
      </div>
      <div hidden={view !== "Experiments"}>
        <div className="workspace-grid">
          <div className="stack">
            {view === "Experiments" && chart}
            <Panel title="Quote comparison" tag="DEMO / INR">
              <QuoteComparison key={state.run} book={book} price={price}
                available={fixtureMode || status === "connected"} />
            </Panel>
          </div>
          <div className="stack">
          {fixtureMode ? <>
            <Panel title="Replay controls">
              <div className="replay-controls">
                <p className="muted" role="status">{replayPaused ? "Sample trades are paused." : "One sample trade plays each second."}</p>
                <button className="bg-slate-800" onClick={() => {
                  pauseReplay.current = !pauseReplay.current;
                  setReplayPaused(pauseReplay.current);
                }}>{replayPaused ? "Resume replay" : "Pause replay"}</button>
              </div>
            </Panel>
            <Panel title="Recent trades" tag="Last 30"><TradeTape trades={state.trades} /></Panel>
            <Panel title="Market terms"><MetricsPanel definitionsOnly /></Panel>
          </> : <>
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
          </>}
          </div>
        </div>
      </div>
      <footer><strong>Market Lab</strong><span>Educational exchange · Virtual funds only</span></footer>
    </main>
  );
}

function viewFromAddress(): View {
  const name = location.hash.slice(1).toLowerCase();
  return destinations.find(item => item.name.toLowerCase() === name)?.name ?? "Overview";
}

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <App />
  </StrictMode>,
);
