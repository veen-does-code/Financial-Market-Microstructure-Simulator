import type { OrderRequest } from "../types/market";
const fixtureBuild = import.meta.env.VITE_DATA_MODE === "fixture";
export const canSwitchReplay = !fixtureBuild &&
  (import.meta.env.DEV || import.meta.env.VITE_ENABLE_DEMO_REPLAY === "true");
export const fixtureMode = fixtureBuild ||
  (canSwitchReplay && new URLSearchParams(location.search).get("demo") === "1");
export const wsUrl =
  import.meta.env.VITE_WS_URL ||
  `${location.protocol === "https:" ? "wss" : "ws"}://${location.host}/ws/market`;
export async function request(path: string, method: string, body?: unknown) {
  const response = await fetch(
    `${import.meta.env.VITE_API_URL || ""}/api/v1${path}`,
    {
      method,
      headers: { "Content-Type": "application/json" },
      body: body === undefined ? undefined : JSON.stringify(body),
    },
  );
  if (!response.ok)
    throw Error(
      (await response.text()).slice(0, 300) || `HTTP ${response.status}`,
    );
  return response.status === 204 ? null : response.json();
}
export const submitOrder = (order: OrderRequest) =>
  request("/orders", "POST", order);
