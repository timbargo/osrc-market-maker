from __future__ import annotations

from pydantic import BaseModel


class ItemMapping(BaseModel):
    id: int
    name: str
    examine: str | None = None
    members: bool = False
    lowalch: int | None = None
    highalch: int | None = None
    limit: int | None = None
    value: int = 0
    icon: str | None = None


class LatestPrice(BaseModel):
    high: int | None = None
    highTime: int | None = None
    low: int | None = None
    lowTime: int | None = None


class AveragePrice(BaseModel):
    avgHighPrice: int | None = None
    highPriceVolume: int | None = None
    avgLowPrice: int | None = None
    lowPriceVolume: int | None = None


class TimeseriesPoint(BaseModel):
    timestamp: int
    avgHighPrice: int | None = None
    avgLowPrice: int | None = None
    highPriceVolume: int | None = None
    lowPriceVolume: int | None = None


class FlipOpportunity(BaseModel):
    item_id: int
    name: str
    buy_price: int
    sell_price: int
    margin: int
    tax: int
    profit: int
    roi: float
    buy_limit: int | None = None
    profit_per_limit: int | None = None
    volume: int | None = None
    buy_volume: int | None = None
    sell_volume: int | None = None
    high_time: int | None = None
    low_time: int | None = None
    members: bool = False
    highalch: int | None = None
    staleness: int = 0
