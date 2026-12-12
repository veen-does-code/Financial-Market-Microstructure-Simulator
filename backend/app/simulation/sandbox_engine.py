"""SandboxEngine: a small stand-in that follows the v2 engine contract.

Owner: M2. NOT the real engine (that is M1's `app.engine`). It exists so the simulation,
agents and tuning harness can run today. It has the same method names and semantics, so
swapping in the real engine is a one-line change. Do not add features here.
"""
from __future__ import annotations

from dataclasses import replace

from .engine_types import (
    BUY, SELL, LIMIT, MARKET, OPEN, PARTIALLY_FILLED, FILLED, CANCELLED, REJECTED,
    BookLevel, CancelResult, ExecutionTrace, NewOrder, Order, Snapshot, SubmitResult,
    Trade, TraceFill,
)


class SandboxEngine:
    def __init__(self) -> None:
        self.reset()

    def reset(self, seed_orders: list[NewOrder] | None = None) -> None:
        self._seq = 0
        self._tseq = 0
        self._orders: dict[str, Order] = {}
        self._book: dict[str, dict[int, list[Order]]] = {BUY: {}, SELL: {}}
        self._last: int | None = None
        self._tick = 0
        for o in seed_orders or []:
            self.submit(o)

    # -- helpers ---------------------------------------------------------
    def _best(self, side: str) -> int | None:
        prices = list(self._book[side])
        if not prices:
            return None
        return max(prices) if side == BUY else min(prices)

    @staticmethod
    def _mid(bid: int | None, ask: int | None) -> float | None:
        return (bid + ask) / 2 if bid is not None and ask is not None else None

    def _depth_at(self, side: str, price: int) -> int:
        return sum(o.remaining for o in self._book[side].get(price, []))

    # -- interface -------------------------------------------------------
    def submit(self, new: NewOrder) -> SubmitResult:
        self._tick = max(self._tick, new.sim_tick)
        self._seq += 1
        order = Order(id=f"O-{self._seq:06d}", seq=self._seq, sim_tick=new.sim_tick,
                      owner=new.owner, side=new.side, type=new.type,
                      quantity=new.quantity, price=new.price)
        self._orders[order.id] = order
        bid, ask = self._best(BUY), self._best(SELL)
        trace = ExecutionTrace(order.id, order.side, order.quantity, 0, order.quantity,
                               bid, ask, self._mid(bid, ask))

        bad = None
        if not isinstance(new.quantity, int) or new.quantity <= 0:
            bad = "INVALID_QUANTITY"
        elif new.type == LIMIT and (not isinstance(new.price, int) or new.price <= 0):
            bad = "INVALID_PRICE"
        elif new.type == MARKET and new.price is not None:
            bad = "INVALID_PRICE"
        if bad:
            order.status = REJECTED
            return SubmitResult(replace(order), [], trace, bad)

        opp = SELL if order.side == BUY else BUY
        trades: list[Trade] = []
        while order.remaining > 0:
            best = self._best(opp)
            if best is None:
                break
            if order.type == LIMIT and (
                (order.side == BUY and best > order.price) or
                (order.side == SELL and best < order.price)
            ):
                break
            maker = self._book[opp][best][0]
            before = self._depth_at(opp, best)
            qty = min(order.remaining, maker.remaining)
            maker.filled_qty += qty
            order.filled_qty += qty
            maker.status = FILLED if maker.remaining == 0 else PARTIALLY_FILLED
            if maker.remaining == 0:
                self._book[opp][best].pop(0)
                if not self._book[opp][best]:
                    del self._book[opp][best]
            self._tseq += 1
            self._last = best
            trades.append(Trade(f"T-{self._tseq:06d}", self._tseq, new.sim_tick, best, qty,
                                order.id, maker.id, order.side))
            trace.fills.append(TraceFill(len(trace.fills) + 1, maker.id, best, qty,
                                         before, before - qty))

        trace.filled_qty = order.filled_qty
        trace.unfilled_qty = order.quantity - order.filled_qty
        trace.levels_consumed = len({f.price for f in trace.fills})
        if trace.fills:
            notional = sum(f.price * f.quantity for f in trace.fills)
            trace.avg_price = notional / trace.filled_qty

        rejected = None
        if order.remaining > 0:
            if order.type == LIMIT:
                self._book[order.side].setdefault(order.price, []).append(order)
                order.status = PARTIALLY_FILLED if order.filled_qty else OPEN
            else:  # market remainder never rests
                order.cancelled_qty = order.remaining
                order.status = PARTIALLY_FILLED if order.filled_qty else CANCELLED
                if not order.filled_qty:
                    rejected = "NO_LIQUIDITY"
        else:
            order.status = FILLED
        return SubmitResult(replace(order), trades, trace, rejected)

    def cancel(self, order_id: str) -> CancelResult:
        order = self._orders.get(order_id)
        if order is None:
            return CancelResult(None, 0, "UNKNOWN_ORDER")
        if order.status in (FILLED, CANCELLED, REJECTED) or order.remaining <= 0:
            return CancelResult(replace(order), 0, "ALREADY_FINAL")
        level = self._book[order.side].get(order.price, [])
        if order in level:
            level.remove(order)
            if not level:
                del self._book[order.side][order.price]
        qty = order.remaining
        order.cancelled_qty += qty
        order.status = CANCELLED
        return CancelResult(replace(order), qty, None)

    def snapshot(self, depth: int = 10) -> Snapshot:
        def levels(side: str, rev: bool) -> list[BookLevel]:
            out = []
            for p in sorted(self._book[side], reverse=rev)[:depth]:
                out.append(BookLevel(p, sum(o.remaining for o in self._book[side][p]),
                                     len(self._book[side][p])))
            return out
        bid, ask = self._best(BUY), self._best(SELL)
        return Snapshot(self._tick, levels(BUY, True), levels(SELL, False), bid, ask,
                        self._mid(bid, ask), self._last,
                        ask - bid if bid is not None and ask is not None else None)

    def get_order(self, order_id: str) -> Order | None:
        o = self._orders.get(order_id)
        return replace(o) if o else None
