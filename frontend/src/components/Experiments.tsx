import { useState } from "react";
import { request } from "../services/api";
import type { Book } from "../types/market";
const scenarios = ["LIQUIDITY_DROUGHT", "NEWS_SHOCK", "FLASH_CRASH"] as const;
const labels = ["Liquidity drought", "News shock", "Flash crash"];
function snapshot(book?: Book, metrics?: Record<string, unknown>) {
  const depth = book
    ? [...book.bids.slice(0, 5), ...book.asks.slice(0, 5)].reduce(
        (sum, l) => sum + l.quantity,
        0,
      )
    : null;
  return [book?.spread ?? null, depth, metrics?.mid ?? null];
}
export default function Experiments({
  enabled,
  book,
  scenario,
  metrics,
}: {
  enabled: boolean;
  book?: Book;
  scenario?: Record<string, unknown>;
  metrics?: Record<string, unknown>;
}) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [baseline, setBaseline] = useState<unknown[] | null>(null);
  const current = snapshot(book, metrics);
  async function act(path: string, experiment = false) {
    setBusy(true);
    setError("");
    if (experiment) {
      setBaseline(current);
    }
    try {
      await request(path, "POST");
    } catch (e) {
      setError(String(e));
      if (experiment) setBaseline(null);
    } finally {
      setBusy(false);
    }
  }
  const running = book?.simulation_status === "RUNNING";
  return (
    <div className="p-3 space-y-3">
      <p className="muted">
        Simulation: {book?.simulation_status ?? "Waiting for backend"}
      </p>
      <div className="grid grid-cols-2 gap-2">
        <button
          className="bg-slate-800"
          disabled={!enabled || busy || !book || running}
          onClick={() => act("/simulation/start")}
        >
          Start
        </button>
        <button
          className="bg-slate-800"
          disabled={!enabled || busy || !running}
          onClick={() => act("/simulation/pause")}
        >
          Pause
        </button>
      </div>
      {scenarios.map((name, i) => (
        <button
          key={name}
          className="w-full bg-slate-800 text-left"
          disabled={!enabled || busy || !running}
          onClick={() => act("/scenarios/" + name, true)}
        >
          {labels[i]}
        </button>
      ))}
      <p role="status" className="text-xs text-teal-300">
        {scenario
          ? `${String(scenario.scenario)} · ${String(scenario.status)} · tick ${String(scenario.sim_tick ?? "—")}`
          : "No scenario event received"}
      </p>
      {baseline && (
        <div className="space-y-2">
          <p className="muted">Observed impact · before vs now</p>
          {["Spread", "Top 5 depth (both sides)", "Mid price"].map(
            (label, i) => (
              <div key={label} className="text-xs">
                <span className="muted">{label}</span>
                <div>
                  {String(baseline[i] ?? "—")} → {String(current[i] ?? "—")}
                </div>
              </div>
            ),
          )}
        </div>
      )}
      {error && (
        <p role="alert" className="text-xs text-rose-300 break-words">
          {error}
        </p>
      )}
    </div>
  );
}
