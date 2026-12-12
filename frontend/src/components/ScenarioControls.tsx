import { useState } from "react";
import { fixtureMode, request } from "../services/api";
import type { Book } from "../types/market";

const scenarios = [
  ["LIQUIDITY_DROUGHT", "Liquidity drought", "See what happens when fewer orders are available."],
  ["NEWS_SHOCK", "News shock", "Watch traders react to sudden news."],
  ["FLASH_CRASH", "Flash crash", "Explore a sharp burst of selling."],
];

export default function ScenarioControls({ enabled, book, scenario, onSimulation }: {
  enabled: boolean;
  book?: Book;
  scenario?: Record<string, unknown>;
  onSimulation: (result: { run_id: string; status: string; speed: number }) => void;
}) {
  const [pending, setPending] = useState("");
  const [error, setError] = useState("");
  const disabled = !enabled || !book || !!pending;
  const running = book?.simulation_status === "RUNNING";
  async function act(path: string, multiplier?: number) {
    if (disabled) return;
    setPending(path);
    setError("");
    try {
      const response = await request(path, "POST", multiplier ? { multiplier } : undefined);
      if (path.startsWith("/simulation/")) onSimulation(response);
    } catch (err) {
      setError(String(err));
    } finally {
      setPending("");
    }
  }
  return <div className="space-y-3 p-3 text-xs" aria-busy={!!pending}>
    {fixtureMode && <p className="muted">Open the live workspace to run experiments.</p>}
    <p role="status">{pending ? "Sending command…" : book?.simulation_status ?? "Waiting for simulation"}</p>
    <div className="grid grid-cols-3 gap-2">
      {["start", "pause", "reset"].map(action => <button className="bg-slate-800 capitalize" key={action}
        disabled={disabled || (action === "start" && running) || (action === "pause" && !running)}
        onClick={() => act("/simulation/" + action)}>{action}</button>)}
    </div>
    <label>Simulation speed
      <select disabled={disabled} value={book?.speed ?? 1}
        onChange={e => act("/simulation/speed", Number(e.target.value))}>
        {[...new Set([0.5, 1, 2, 5, 10, book?.speed ?? 1])].map(speed =>
          <option key={speed} value={speed}>{speed}×</option>)}
      </select>
    </label>
    <p className="muted">{scenario ? String(scenario.scenario) + " · " + String(scenario.status) : "Choose a market event"}</p>
    {scenarios.map(([id, label, description]) => <button key={id} className="scenario-choice"
      disabled={disabled || book?.mode !== "simulation" || (scenario?.scenario === id && scenario.status === "STARTED")}
      onClick={() => act("/scenarios/" + id)}><b>{label}</b><span>{description}</span></button>)}
    {error && <p role="alert" className="warning">{error}</p>}
  </div>;
}
