import test from "node:test";
import assert from "node:assert/strict";
import { initial, reduce } from "../src/services/store.ts";

const send = (s, event, payload, run_id = "A") => reduce(s, { event, payload, run_id });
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
