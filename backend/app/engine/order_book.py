"""FIFO at each price, with indexed order history and lazy queue deletion."""

from collections import deque
from dataclasses import dataclass, field
from heapq import heappop, heappush, nlargest, nsmallest

from .order import Order, Side


@dataclass(frozen=True, slots=True)
class BookLevel:
    price: int
    quantity: int
    order_count: int


@dataclass(slots=True)
class _PriceQueue:
    ids: deque[str] = field(default_factory=deque)
    quantity: int = 0
    order_count: int = 0


class OrderBook:
    def __init__(self) -> None:
        self.orders: dict[str, Order] = {}
        self._levels: dict[Side, dict[int, _PriceQueue]] = {Side.BUY: {}, Side.SELL: {}}
        self._prices: dict[Side, list[int]] = {Side.BUY: [], Side.SELL: []}

    def record_submission(self, order: Order) -> None:
        self.orders[order.id] = order
        if not order.resting_qty:
            return
        side, price = order.side, order.price
        assert price is not None
        levels = self._levels[side]
        if price not in levels:
            levels[price] = _PriceQueue()
            heappush(self._prices[side], -price if side == Side.BUY else price)

        level = levels[price]
        level.ids.append(order.id)
        level.quantity += order.resting_qty
        level.order_count += 1

    def best(self, side: Side) -> Order | None:
        prices, levels = self._prices[side], self._levels[side]
        while prices:
            price = -prices[0] if side == Side.BUY else prices[0]
            level = levels[price]
            while level.ids:
                first = self.orders[level.ids[0]]
                if first.resting_qty:
                    return first
                level.ids.popleft()
            heappop(prices)
            del levels[price]
        return None

    def update_resting(self, updated: Order) -> int:
        """Apply a fill or cancellation in O(1) and return the prior level depth."""
        previous = self.orders[updated.id]
        assert previous.price is not None
        level = self._levels[previous.side][previous.price]
        depth_before = level.quantity
        level.quantity -= previous.resting_qty - updated.resting_qty
        if not updated.resting_qty:
            level.order_count -= 1
        self.orders[updated.id] = updated
        return depth_before

    def levels(self, side: Side, depth: int) -> list[BookLevel]:
        levels = self._levels[side]
        live_prices = (price for price, level in levels.items() if level.order_count)
        select = nlargest if side == Side.BUY else nsmallest
        return [
            BookLevel(price, levels[price].quantity, levels[price].order_count)
            for price in select(depth, live_prices)
        ]
