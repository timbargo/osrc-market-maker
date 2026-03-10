from __future__ import annotations

import time
from dataclasses import dataclass

from osrs_ge.api import GrandExchangeClient
from osrs_ge.models import FlipOpportunity
from osrs_ge.tax import calculate_profit, calculate_tax


@dataclass
class FlipFilters:
    min_margin: int = 0
    min_roi: float = 0.0
    min_volume: int = 0
    min_profit: int = 0
    max_buy_price: int | None = None
    members: bool | None = None
    max_stale_seconds: int = 0


async def find_flips(
    client: GrandExchangeClient,
    filters: FlipFilters | None = None,
    sort_by: str = "profit",
    limit: int = 25,
) -> list[FlipOpportunity]:
    if filters is None:
        filters = FlipFilters()

    mapping = await client.get_mapping_by_id()
    latest = await client.get_latest()
    avg_5m = await client.get_5m()

    now = int(time.time())
    results: list[FlipOpportunity] = []

    for item_id, price in latest.items():
        if price.high is None or price.low is None:
            continue
        if price.highTime is None or price.lowTime is None:
            continue

        staleness = now - min(price.highTime, price.lowTime)

        if price.low <= 0:
            continue

        item = mapping.get(item_id)
        if item is None:
            continue

        if filters.members is not None and item.members != filters.members:
            continue

        buy_price = price.low
        sell_price = price.high
        margin = sell_price - buy_price

        if margin <= 0:
            continue

        tax = calculate_tax(sell_price)
        profit = calculate_profit(buy_price, sell_price)

        if profit <= 0:
            continue

        roi = profit / buy_price

        vol_data = avg_5m.get(item_id)
        volume = None
        buy_volume = None
        sell_volume = None
        if vol_data:
            buy_volume = vol_data.lowPriceVolume
            sell_volume = vol_data.highPriceVolume
            if buy_volume is not None or sell_volume is not None:
                volume = (buy_volume or 0) + (sell_volume or 0)

        profit_per_limit = profit * item.limit if item.limit else None

        if margin < filters.min_margin:
            continue
        if roi < filters.min_roi:
            continue
        if profit < filters.min_profit:
            continue
        if filters.min_volume and (volume is None or volume < filters.min_volume):
            continue
        if filters.max_buy_price and buy_price > filters.max_buy_price:
            continue

        results.append(
            FlipOpportunity(
                item_id=item_id,
                name=item.name,
                buy_price=buy_price,
                sell_price=sell_price,
                margin=margin,
                tax=tax,
                profit=profit,
                roi=roi,
                buy_limit=item.limit,
                profit_per_limit=profit_per_limit,
                volume=volume,
                buy_volume=buy_volume,
                sell_volume=sell_volume,
                high_time=price.highTime,
                low_time=price.lowTime,
                members=item.members,
                highalch=item.highalch,
                staleness=staleness,
            )
        )

    sort_keys: dict[str, callable] = {  # type: ignore[type-arg]
        "profit": lambda f: f.profit,
        "roi": lambda f: f.roi,
        "margin": lambda f: f.margin,
        "volume": lambda f: f.volume or 0,
        "profit_per_limit": lambda f: f.profit_per_limit or 0,
    }
    key_fn = sort_keys.get(sort_by, sort_keys["profit"])
    results.sort(key=key_fn, reverse=True)
    return results[:limit] if limit > 0 else results
