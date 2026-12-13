import test from "node:test";
import assert from "node:assert/strict";
import { initial, reduce } from "../src/services/store.ts";

const send = (s, event, payload, run_id = "A") => reduce(s, { event, payload, run_id });

test("a reconnect snapshot updates the last price even when trades were missed", () => {
  let state = send(initial, "trade", { trade_id: "one", price: "99.00" });
  state = send(state, "book_snapshot", { last_trade_price: "101.00" });
  assert.equal(state.lastTradePrice, "101.00");
  state = send(state, "trade", { trade_id: "two", price: "101.25" });
  assert.equal(state.lastTradePrice, "101.25");
  assert.equal(send(state, "book_snapshot", {}, "B").lastTradePrice, undefined);
});
test("updates follow the order, preserve selection and stop at reset", () => {
  let state = send(initial, "book_snapshot", {});
  for (const order_id of ["one", "two"]) {
    state = send(state, "order_update", { order_id });
  }
  state = send(state, "submitted", { order_id: "two" });
  const detail = { order_id: "one", text: "verified", impact_status: "available" };
  state = send(state, "fill_explanation", detail);
  assert.equal(state.selected, "two");
  assert.equal(state.orders[0].explanation, undefined);
  assert.equal(state.orders[1].explanation, "verified");
  state = reduce(state, { event: "select", id: "one" });
  state = send(state, "refresh", { order_id: "one" });
  assert.equal(state.orders[1].explanation, "verified");
  state = send(state, "fill_explanation", { ...detail, narrated: "simplified" });
  assert.equal(state.orders[1].fill_explanation.narrated, "simplified");
  assert.equal(state.orders[1].explanation, "verified");
  state = send(state, "book_snapshot", {}, "B");
  assert.equal(state.selected, undefined);
  assert.deepEqual(state.orders, []);
  assert.equal(send(state, "fill_explanation", detail), state);
  assert.equal(send(state, "submitted", { order_id: "one" }), state);
});

test("confirmed controls preserve the book and reset clears the scenario", () => {
  const book = { asks: [], bids: [], simulation_status: "PAUSED", speed: 1 };
  let state = send(initial, "book_snapshot", book);
  state = send(state, "simulation", { status: "RUNNING", speed: 2 });
  assert.deepEqual(state.latest.book_snapshot, { ...book, simulation_status: "RUNNING", speed: 2 });
  state = send(state, "scenario_update", { scenario: "FLASH_CRASH", status: "STARTED" });
  assert.equal(state.latest.scenario_update.status, "STARTED");
  state = send(state, "book_snapshot", book, "B");
  assert.equal(state.latest.scenario_update, undefined);
  assert.equal(state.latest.book_snapshot.speed, 1);
});
