from __future__ import annotations

from dataclasses import dataclass

from osrs_ge.api import GrandExchangeClient
from osrs_ge.models import TimeseriesPoint
from osrs_ge.tax import calculate_profit


@dataclass
class TrendSummary:
    item_id: int
    name: str
    avg_margin: float
    margin_consistency: float  # % of intervals with positive margin
    avg_daily_volume: float
    price_volatility: float  # std dev / mean of prices
    best_hours: list[int]  # hours (UTC) with highest avg margin


async def analyze_trends(
    client: GrandExchangeClient,
    item_id: int,
    timestep: str = "1h",
) -> TrendSummary | None:
    mapping = await client.get_mapping_by_id()
    meta = mapping.get(item_id)
    if not meta:
        return None

    data = await client.get_timeseries(item_id, timestep)
    if len(data) < 2:
        return None

    margins: list[int] = []
    prices: list[int] = []
    volumes: list[int] = []
    hourly_margins: dict[int, list[int]] = {}

    for point in data:
        if point.avgHighPrice is None or point.avgLowPrice is None:
            continue

        margin = calculate_profit(point.avgLowPrice, point.avgHighPrice)
        margins.append(margin)
        prices.append(point.avgHighPrice)

        vol = (point.highPriceVolume or 0) + (point.lowPriceVolume or 0)
        volumes.append(vol)

        hour = (point.timestamp // 3600) % 24
        hourly_margins.setdefault(hour, []).append(margin)

    if not margins:
        return None

    avg_margin = sum(margins) / len(margins)
    positive = sum(1 for m in margins if m > 0)
    consistency = positive / len(margins)

    mean_price = sum(prices) / len(prices) if prices else 1
    variance = sum((p - mean_price) ** 2 for p in prices) / len(prices) if prices else 0
    volatility = (variance ** 0.5) / mean_price if mean_price > 0 else 0

    # Estimate daily volume from interval data
    hours_factor = {"5m": 288, "1h": 24, "6h": 4, "24h": 1}
    intervals_per_day = hours_factor.get(timestep, 24)
    avg_vol_per_interval = sum(volumes) / len(volumes) if volumes else 0
    avg_daily_volume = avg_vol_per_interval * intervals_per_day

    # Best hours
    hourly_avg = {h: sum(m) / len(m) for h, m in hourly_margins.items() if m}
    best_hours = sorted(hourly_avg, key=hourly_avg.get, reverse=True)[:3]  # type: ignore[arg-type]

    return TrendSummary(
        item_id=item_id,
        name=meta.name,
        avg_margin=avg_margin,
        margin_consistency=consistency,
        avg_daily_volume=avg_daily_volume,
        price_volatility=volatility,
        best_hours=best_hours,
    )


async def find_consistent_flips(
    client: GrandExchangeClient,
    item_ids: list[int],
    min_consistency: float = 0.6,
    timestep: str = "1h",
) -> list[TrendSummary]:
    results: list[TrendSummary] = []
    for item_id in item_ids:
        summary = await analyze_trends(client, item_id, timestep)
        if summary and summary.margin_consistency >= min_consistency:
            results.append(summary)
    results.sort(key=lambda s: s.margin_consistency, reverse=True)
    return results
