import asyncio

import httpx
import pytest

from app.analytics.narration import narrate

TEXT = "Spread cost: ₹0.02. Depth cost: ₹0.01."
NUMBERS = {"spread_cost_ticks": "₹0.02", "depth_cost_ticks": "₹0.01"}
VALID = "Cost of crossing the spread: ₹0.02. Additional cost from book depth: ₹0.01."


@pytest.mark.parametrize("candidate", [
    VALID, VALID.replace("₹0.02", ""), VALID.replace("₹0.02", "₹0.05"),
    VALID + " Buy now.", VALID.replace("₹0.01", "₹0.01 ₹0.01"),
    "Depth cost: ₹0.02. Spread cost: ₹0.01.", VALID.replace("cost", "profit"),
    None, {}, TEXT, 401, 429, 500, "timeout",
])
def test_only_valid_rephrases(monkeypatch, candidate):
    monkeypatch.setenv("FEATHERLESS_API_KEY", "mock")

    async def post(self, url, **kwargs):
        if candidate == "timeout":
            raise httpx.ReadTimeout("timeout")
        status = candidate if isinstance(candidate, int) else 200
        data = {} if candidate is None else {"choices": [{"message": {"content": candidate}}]}
        return httpx.Response(status, json=data, request=httpx.Request("POST", url))

    monkeypatch.setattr(httpx.AsyncClient, "post", post)
    result = asyncio.run(narrate(TEXT, NUMBERS))
    assert result == (VALID if candidate == VALID else None)


def test_no_key(monkeypatch):
    monkeypatch.delenv("FEATHERLESS_API_KEY", raising=False)
    assert asyncio.run(narrate(TEXT, NUMBERS)) is None


@pytest.mark.parametrize("reset", [False, True])
def test_delivery_after_settlement_only(monkeypatch, reset):
    from app.api.simulation_runtime import SimulationRuntime
    from app.models.schemas import OrderRequest
    from app.realtime.broadcaster import Broadcaster

    async def run():
        events = []
        runtime = SimulationRuntime(Broadcaster())
        monkeypatch.setattr(runtime.broadcaster, "publish",
                            lambda event, run, payload: events.append((event, run, payload)))
        runtime.simulation_loop.agents = []
        release = asyncio.Event()

        async def delayed(text, numbers):
            await release.wait()
            return text.replace("BUY order filled", "Your buy order filled")

        monkeypatch.setenv("FEATHERLESS_API_KEY", "mock")
        monkeypatch.setattr("app.api.engine_runtime.narrate", delayed)
        order = runtime.submit(OrderRequest(side="BUY", type="MARKET", quantity=100))
        assert order.explanation and not runtime._narrations
        runtime.start()
        for _ in range(3):
            runtime.tick()
        assert len(runtime._narrations) == 1
        await asyncio.sleep(0)
        settled = runtime.get_order(order.order_id)
        assert settled.fill_explanation.narrated is None
        tasks = list(runtime._narrations)
        if reset:
            runtime.reset()
        release.set()
        await asyncio.gather(*tasks, return_exceptions=True)
        narrated = [p for event, run, p in events if event == "fill_explanation" and p["narrated"]]
        if reset:
            assert not narrated
            assert runtime.get_order(order.order_id) is None
        else:
            assert len(narrated) == 1
            latest = runtime.get_order(order.order_id)
            assert latest.explanation == settled.explanation
            assert latest.fill_explanation.narrated == narrated[0]["narrated"]
            assert latest.fill_explanation.narrated.startswith("Your buy order")

    asyncio.run(run())


def test_live_echo_regression_and_approved_phrase_swaps(monkeypatch):
    from app.analytics.narration import VALUE

    text = (
        "BUY order filled 100 of 100 units. Fills: 60 at ₹100.07, then 40 at ₹100.10. "
        "Average fill price: ₹100.082. Reference price: ₹100.00. Slippage: ₹0.082 "
        "(8.20 bps). Spread cost: ₹0.07. Depth cost: ₹0.012. Five-tick impact: ₹0.02."
    )
    numbers = {str(i): value for i, value in enumerate(VALUE.findall(text))}
    approved = text.replace("BUY order filled", "Your buy order filled")
    swapped = approved.replace("Spread cost: ₹0.07. Depth cost: ₹0.012.",
                               "Spread cost: ₹0.012. Depth cost: ₹0.07.")
    monkeypatch.setenv("FEATHERLESS_API_KEY", "mock")

    async def post(self, url, **kwargs):
        system, user = kwargs["json"]["messages"]
        assert "MUST use the approved replacement for the first sentence" in system["content"]
        assert text in user["content"]
        assert "Your buy order filled 100 of 100 units." in user["content"]
        return httpx.Response(200, request=httpx.Request("POST", url),
                              json={"choices": [{"message": {"content": candidate}}]})

    monkeypatch.setattr(httpx.AsyncClient, "post", post)
    for candidate in (text, swapped, approved.replace("buy", "sell"), approved):
        result = asyncio.run(narrate(text, numbers))
        assert result == (approved if candidate == approved else None)
