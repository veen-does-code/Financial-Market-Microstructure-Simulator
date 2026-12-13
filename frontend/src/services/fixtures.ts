import type { MarketEvent, Book } from "../types/market";
const book: Book = {
  asks: [
    { price: "100.00", quantity: 40 },
    { price: "100.50", quantity: 35 },
    { price: "101.00", quantity: 25 },
    { price: "101.50", quantity: 120 },
    { price: "102.00", quantity: 180 },
  ],
  bids: [
    { price: "99.50", quantity: 60 },
    { price: "99.00", quantity: 90 },
    { price: "98.50", quantity: 110 },
    { price: "98.00", quantity: 150 },
    { price: "97.50", quantity: 220 },
  ],
  spread: "0.50",
};
export function replay(emit: (e: MarketEvent) => void, paused = () => false) {
  let i = 0;
  const prices = [
    "99.50",
    "99.60",
    "99.75",
    "99.65",
    "99.80",
    "99.95",
    "100.00",
    "99.90",
    "100.10",
    "100.25",
    "100.15",
    "100.30",
    "100.45",
    "100.35",
    "100.50",
    "100.20",
    "100.10",
    "99.95",
    "100.00",
    "100.15",
    "100.30",
    "100.50",
    "100.65",
    "100.55",
  ];
  const start = Date.now() - 60000;
  const trade = () => {
    const timestamp = new Date(start + i * 1000).toISOString();
    emit({
      event: "trade",
      run_id: "fixture",
      timestamp,
      payload: {
        trade_id: `fixture-${i}`,
        price: prices[i % prices.length],
        quantity: [40, 35, 25, 60][i % 4],
        side: i % 2 ? "BUY" : "SELL",
        timestamp,
      },
    });
    i++;
  };
  emit({
    event: "book_snapshot",
    run_id: "fixture",
    timestamp: new Date().toISOString(),
    payload: book,
  });
  for (let j = 0; j < 60; j++) trade();
  const timer = setInterval(() => { if (!paused()) trade(); }, 1000);
  return () => clearInterval(timer);
}
