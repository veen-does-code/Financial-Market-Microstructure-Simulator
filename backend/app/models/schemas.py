"""Public API and WebSocket contracts owned by M3.

Financial prices cross the JSON boundary as decimal strings. Engine-side tick
conversion belongs in the integration adapter once M1 fixes the tick size.
"""

from datetime import datetime
from decimal import Decimal
from enum import StrEnum
from typing import Any

from pydantic import BaseModel, Field, field_serializer, model_validator


class Side(StrEnum):
    BUY = "BUY"
    SELL = "SELL"


class OrderType(StrEnum):
    MARKET = "MARKET"
    LIMIT = "LIMIT"


class OrderStatus(StrEnum):
    ACCEPTED = "ACCEPTED"
    PARTIALLY_FILLED = "PARTIALLY_FILLED"
    FILLED = "FILLED"
    CANCELLED = "CANCELLED"
    UNFILLED = "UNFILLED"
    REJECTED = "REJECTED"


class SimulationStatus(StrEnum):
    PAUSED = "PAUSED"
    RUNNING = "RUNNING"


class ScenarioName(StrEnum):
    LIQUIDITY_DROUGHT = "LIQUIDITY_DROUGHT"
    NEWS_SHOCK = "NEWS_SHOCK"
    FLASH_CRASH = "FLASH_CRASH"


class OrderRequest(BaseModel):
    symbol: str = Field(default="DEMO", pattern=r"^DEMO$")
    side: Side
    type: OrderType
    quantity: int = Field(gt=0, strict=True)
    limit_price: Decimal | None = Field(default=None, gt=0, allow_inf_nan=False)

    @model_validator(mode="after")
    def validate_limit_price(self) -> "OrderRequest":
        if self.type is OrderType.LIMIT and self.limit_price is None:
            raise ValueError("limit_price is required for LIMIT orders")
        if self.type is OrderType.MARKET and self.limit_price is not None:
            raise ValueError("limit_price is not allowed for MARKET orders")
        return self

    @field_serializer("limit_price", when_used="json")
    def serialize_price(self, value: Decimal | None) -> str | None:
        return str(value) if value is not None else None


class Fill(BaseModel):
    trade_id: str
    resting_order_id: str
    price: Decimal
    quantity: int = Field(gt=0)
    sequence: int = Field(ge=1)

    @field_serializer("price", when_used="json")
    def serialize_price(self, value: Decimal) -> str:
        return str(value)


class OrderView(BaseModel):
    order_id: str
    run_id: str
    symbol: str
    side: Side
    type: OrderType
    quantity: int
    limit_price: Decimal | None
    filled_quantity: int
    remaining_quantity: int
    status: OrderStatus
    fills: list[Fill] = Field(default_factory=list)
    explanation: str | None = None

    @field_serializer("limit_price", when_used="json")
    def serialize_price(self, value: Decimal | None) -> str | None:
        return str(value) if value is not None else None


class PriceLevel(BaseModel):
    price: Decimal
    quantity: int = Field(ge=0)

    @field_serializer("price", when_used="json")
    def serialize_price(self, value: Decimal) -> str:
        return str(value)


class MarketView(BaseModel):
    run_id: str
    mode: str
    symbol: str = "DEMO"
    simulation_status: SimulationStatus
    speed: float
    bids: list[PriceLevel]
    asks: list[PriceLevel]
    last_trade_price: Decimal | None = None

    @field_serializer("last_trade_price", when_used="json")
    def serialize_price(self, value: Decimal | None) -> str | None:
        return str(value) if value is not None else None


class SpeedRequest(BaseModel):
    multiplier: float = Field(gt=0, le=10)


class SimulationView(BaseModel):
    run_id: str
    status: SimulationStatus
    speed: float


class ScenarioView(BaseModel):
    run_id: str
    scenario: ScenarioName
    status: str


class EventEnvelope(BaseModel):
    event: str
    timestamp: datetime
    run_id: str
    payload: dict[str, Any]
