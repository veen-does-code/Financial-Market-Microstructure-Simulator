"""Price levels own FIFO queues. The live-order index supports cancellation by ID."""

from collections import deque
from dataclasses import dataclass, field
from heapq import heappop, heappush, nlargest, nsmallest

from .order import Order, Side


@dataclass(frozen=True, slots=True)
class PriceLevel:
    price: int
    quantity: int


@dataclass(slots=True)
class RestingOrder:
    id: str
    side: Side
    price: int
    remaining: int


@dataclass(slots=True)
class _PriceQueue:
    orders: deque[RestingOrder] = field(default_factory=deque)
    quantity: int = 0


class OrderBook:
    def __init__(self) -> None:
        self._levels: dict[Side, dict[int, _PriceQueue]] = {"buy": {}, "sell": {}}
        self._prices: dict[Side, list[int]] = {"buy": [], "sell": []}
        self._open: dict[str, RestingOrder] = {}

    def rest(self, order: Order, remaining: int) -> None:
        assert order.price is not None  # Only limit remainders reach the book.
        side, price = order.side, order.price
        levels = self._levels[side]
        if price not in levels:
            levels[price] = _PriceQueue()
            heappush(self._prices[side], -price if side == "buy" else price)

        resting = RestingOrder(order.id, side, price, remaining)
        level = levels[price]
        level.orders.append(resting)
        level.quantity += remaining
        self._open[order.id] = resting

    def best(self, side: Side) -> RestingOrder | None:
        prices, levels = self._prices[side], self._levels[side]
        while prices:
            price = -prices[0] if side == "buy" else prices[0]
            level = levels[price]
            while level.orders and level.orders[0].remaining == 0:
                level.orders.popleft()
            if level.orders:
                return level.orders[0]
            heappop(prices)
            del levels[price]
        return None

    def reduce(self, order: RestingOrder, quantity: int) -> None:
        order.remaining -= quantity
        self._levels[order.side][order.price].quantity -= quantity
        if order.remaining == 0:
            del self._open[order.id]

    def cancel(self, order_id: str) -> bool:
        resting = self._open.get(order_id)
        if resting is None:
            return False
        # Leave a zero-quantity entry in the FIFO until it reaches the head.
        self.reduce(resting, resting.remaining)
        return True

    def levels(self, side: Side, depth: int) -> tuple[PriceLevel, ...]:
        levels = self._levels[side]
        live_prices = (price for price, level in levels.items() if level.quantity)
        select = nlargest if side == "buy" else nsmallest
        return tuple(PriceLevel(p, levels[p].quantity) for p in select(depth, live_prices))
