// Integration boundaries for M5; no invented metrics or execution traces.
export function MetricsSlot({
  payload,
}: {
  payload?: Record<string, unknown>;
}) {
  const fields = [
    "spread",
    "vwap",
    "depth_bid_top5",
    "depth_ask_top5",
    "imbalance",
    "volume_window",
  ];
  return (
    <div className="p-3 space-y-2">
      {fields.map((field) => (
        <div key={field} className="flex justify-between gap-2 text-xs">
          <span className="muted">{field.replaceAll("_", " ")}</span>
          <strong>
            {typeof payload?.[field] === "number" ||
            typeof payload?.[field] === "string"
              ? String(payload[field])
              : "—"}
          </strong>
        </div>
      ))}
    </div>
  );
}
export function ExplanationSlot({
  payload,
}: {
  payload?: Record<string, unknown>;
}) {
  return (
    <div className="placeholder">
      {payload ? (
        <pre className="whitespace-pre-wrap break-words">
          {JSON.stringify(payload, null, 2)}
        </pre>
      ) : (
        <p>Waiting for backend execution explanation. M5 integration slot.</p>
      )}
    </div>
  );
}
