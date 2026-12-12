import type { Connection, MarketEvent } from "../types/market";
const names = new Set([
  "book_snapshot",
  "trade",
  "order_update",
  "metrics_update",
  "scenario_update",
  "fill_explanation",
]);
export function connect(
  url: string,
  onEvent: (event: MarketEvent) => void,
  onStatus: (status: Connection) => void,
  onError: (message: string) => void,
) {
  let stopped = false,
    socket: WebSocket | undefined,
    timer: ReturnType<typeof setTimeout>,
    attempts = 0;
  function start() {
    if (stopped) return;
    onStatus(attempts ? "reconnecting" : "connecting");
    try {
      socket = new WebSocket(url);
    } catch {
      onError("Invalid WebSocket URL");
      return;
    }
    socket.onopen = () => {
      attempts = 0;
      onStatus("connected");
      onError("");
    };
    socket.onmessage = ({ data }) => {
      try {
        const e = JSON.parse(data);
        if (
          !names.has(e.event) ||
          typeof e.run_id !== "string" ||
          !e.payload ||
          typeof e.timestamp !== "string"
        )
          throw Error();
        if (
          e.event === "book_snapshot" &&
          (!Array.isArray(e.payload.bids) || !Array.isArray(e.payload.asks))
        )
          throw Error();
        if (
          e.event === "trade" &&
          (typeof e.payload.price !== "string" ||
            !Number.isFinite(Number(e.payload.price)) ||
            !e.payload.trade_id ||
            !Number.isFinite(Date.parse(e.payload.timestamp ?? e.timestamp)))
        )
          throw Error();
        if (e.event === "trade") e.payload.timestamp ??= e.timestamp;
        onEvent(e);
      } catch {
        onError("Unsupported market event received; check M3 schema.");
      }
    };
    socket.onerror = () => socket?.close();
    socket.onclose = () => {
      if (stopped) return;
      onStatus("reconnecting");
      timer = setTimeout(start, Math.min(1000 * 2 ** attempts++, 15000));
    };
  }
  start();
  return () => {
    stopped = true;
    clearTimeout(timer);
    socket?.close();
  };
}
