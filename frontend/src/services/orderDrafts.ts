import type { OrderRequest } from "../types/market";

const storageKey = "market-lab.order-drafts.v1";

export function validLimitPrice(price: string) {
  return /^\d+(?:\.\d{1,2}0*)?$/.test(price) && /[1-9]/.test(price);
}

function isDraft(value: unknown): value is OrderRequest {
  if (!value || typeof value !== "object") return false;
  const draft = value as Partial<OrderRequest>;
  return draft.symbol === "DEMO" && (draft.side === "BUY" || draft.side === "SELL")
    && Number.isSafeInteger(draft.quantity) && Number(draft.quantity) > 0
    && ((draft.type === "MARKET" && draft.limit_price === undefined)
      || (draft.type === "LIMIT" && typeof draft.limit_price === "string" && validLimitPrice(draft.limit_price)));
}

export function draftKey(draft: OrderRequest) {
  return [draft.side, draft.type, draft.quantity, draft.limit_price].join("/");
}

export function readDrafts(): OrderRequest[] {
  const raw = localStorage.getItem(storageKey);
  if (!raw) return [];
  try {
    const saved: unknown = JSON.parse(raw);
    return Array.isArray(saved) ? saved.filter(isDraft) : [];
  } catch {
    return [];
  }
}

export function updateDrafts(draft: OrderRequest, action: "save" | "remove") {
  const others = readDrafts().filter(item => draftKey(item) !== draftKey(draft));
  const updated = action === "save" ? [draft, ...others] : others;
  localStorage.setItem(storageKey, JSON.stringify(updated));
  return updated;
}
