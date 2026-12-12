"""Explanation contract using real engine traces without the M2 dependency."""

from dataclasses import dataclass, replace

from app.analytics.explain import explain
from app.engine import ExecutionTrace, Side, TraceFill


@dataclass(frozen=True)
class Metrics:
    avg_fill_price: float | None = 10003
    reference_price: float | None = 10000
    slippage_ticks: float | None = 3
    slippage_bps: float | None = 3
    spread_cost_ticks: float | None = 2
    depth_cost_ticks: float | None = 1
    impact_ticks_5: float | None = -1


TRACE = ExecutionTrace(
    taker_order_id="order-A", side=Side.BUY, requested_qty=4, filled_qty=4,
    unfilled_qty=0, best_bid_before=9998, best_ask_before=10002, mid_before=10000,
    fills=[TraceFill(1, "first", 10002, 2, 2, 0),
           TraceFill(2, "second", 10004, 2, 2, 0)],
    avg_price=10003, levels_consumed=2,
)


def test_multiple_prices_and_exact_display_values():
    result = explain(TRACE, Metrics())
    assert result == explain(TRACE, Metrics())
    assert result.order_id == "order-A"
    assert result.narrated is None
    assert result.text == (
        "BUY order filled 4 of 4 units. Fills: 2 at ₹100.02, then 2 at ₹100.04. "
        "Average fill price: ₹100.03. Reference price: ₹100.00. "
        "Slippage: ₹0.03 (3.00 bps). Spread cost: ₹0.02. Depth cost: ₹0.01. "
        "Five-tick impact: ₹-0.01."
    )
    assert result.numbers == {
        "filled_qty": "4", "requested_qty": "4",
        "fills[0].quantity": "2", "fills[0].price": "₹100.02",
        "fills[1].quantity": "2", "fills[1].price": "₹100.04",
        "avg_fill_price": "₹100.03", "reference_price": "₹100.00",
        "slippage_ticks": "₹0.03", "slippage_bps": "3.00 bps",
        "spread_cost_ticks": "₹0.02", "depth_cost_ticks": "₹0.01",
        "impact_ticks_5": "₹-0.01",
    }


def test_partial_fill_reports_only_the_observed_remainder():
    trace = replace(TRACE, requested_qty=7, unfilled_qty=3)
    result = explain(trace, Metrics())
    assert result.text.split("Fills:")[0] == "BUY order filled 4 of 7 units. Unfilled quantity: 3. "
    assert result.numbers["unfilled_qty"] == "3"


def test_no_fill_has_no_average_or_invented_costs():
    trace = replace(TRACE, filled_qty=0, unfilled_qty=4, fills=[], avg_price=None,
                    levels_consumed=0)
    result = explain(trace, Metrics(None, 10000, None, None, None, None, None))
    assert "filled 0 of 4 units" in result.text
    assert "Average fill price: unavailable." in result.text
    assert "Fills:" not in result.text
    assert result.numbers == {
        "filled_qty": "0", "requested_qty": "4", "unfilled_qty": "4",
        "reference_price": "₹100.00",
    }


def test_supplied_zero_cost_and_missing_impact_are_distinct():
    trace = replace(TRACE, fills=[TRACE.fills[0]], requested_qty=2, filled_qty=2,
                    avg_price=10002, levels_consumed=1)
    metrics = Metrics(avg_fill_price=10002, slippage_ticks=2, slippage_bps=2,
                      depth_cost_ticks=0, impact_ticks_5=None)
    result = explain(trace, metrics)
    assert result.numbers["depth_cost_ticks"] == "₹0.00"
    assert "Depth cost: ₹0.00. Five-tick impact: unavailable." in result.text
    assert "impact_ticks_5" not in result.numbers


def test_sell_keeps_trace_order_and_uses_supplied_metrics():
    trace = replace(
        TRACE, side=Side.SELL, avg_price=9997,
        fills=[TraceFill(1, "first", 9998, 2, 2, 0),
               TraceFill(2, "second", 9996, 2, 2, 0)],
    )
    # Deliberately distinct values detect recomputation from arrival quotes.
    result = explain(trace, Metrics(avg_fill_price=9997, reference_price=9999,
                                    slippage_ticks=2, slippage_bps=2, spread_cost_ticks=1))
    assert "Fills: 2 at ₹99.98, then 2 at ₹99.96." in result.text
    assert "Reference price: ₹99.99. Slippage: ₹0.02 (2.00 bps)." in result.text
    assert "Spread cost: ₹0.01." in result.text


def test_fractional_costs_preserve_the_displayed_breakdown():
    from decimal import Decimal

    for depth, expected in [(0.0, "₹0.00"), (-0.0, "₹0.00"), (0.25, "₹0.0025"),
                            (-0.25, "₹-0.0025"), (1 / 3, "₹0.00333333"),
                            (0.0000001, "₹0.000000001")]:
        om = Metrics(avg_fill_price=10000.5 + depth, slippage_ticks=0.5 + depth,
                     spread_cost_ticks=0.5, depth_cost_ticks=depth)
        result = explain(TRACE, om)
        values = result.numbers
        assert values["depth_cost_ticks"] == expected
        assert f"Depth cost: {expected}." in result.text
        assert values["fills[0].price"] == "₹100.02"
        assert all(value in result.text for value in values.values())
        slip, spread, extra = (Decimal(values[key][1:]) for key in
                               ("slippage_ticks", "spread_cost_ticks", "depth_cost_ticks"))
        assert slip == spread + extra


def test_unmeasurable_impact_after_window_is_no_longer_pending():
    from app.analytics.fill_explanation import describe_fill
    from app.analytics.metrics import order_metrics, update_impact

    metrics = order_metrics(TRACE)
    initial = describe_fill(TRACE, metrics, pending=True)
    settled = describe_fill(TRACE, update_impact(metrics, None), pending=False)
    assert initial.impact_status == "pending"
    assert "Five-tick impact: pending." in initial.text
    assert settled.impact_status == "unavailable"
    assert "Five-tick impact: unavailable." in settled.text
    assert settled.order_metrics["impact_ticks_5"] is None
    assert "impact_ticks_5" not in settled.numbers
