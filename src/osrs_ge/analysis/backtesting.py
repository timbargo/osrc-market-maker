from __future__ import annotations

from dataclasses import dataclass, field

from osrs_ge.api import GrandExchangeClient
from osrs_ge.models import TimeseriesPoint
from osrs_ge.tax import calculate_profit, calculate_tax


@dataclass
class BacktestResult:
    item_id: int
    name: str
    total_profit: int = 0
    total_trades: int = 0
    winning_trades: int = 0
    losing_trades: int = 0
    total_tax_paid: int = 0
    best_trade: int = 0
    worst_trade: int = 0
    avg_profit_per_trade: float = 0.0
    total_volume_traded: int = 0
    trade_log: list[dict] = field(default_factory=list)


async def backtest(
    client: GrandExchangeClient,
    item_id: int,
    timestep: str = "1h",
    buy_limit: int | None = None,
    capital: int | None = None,
) -> BacktestResult | None:
    mapping = await client.get_mapping_by_id()
    meta = mapping.get(item_id)
    if not meta:
        return None

    limit = buy_limit or meta.limit or 1
    data = await client.get_timeseries(item_id, timestep)
    if len(data) < 2:
        return None

    result = BacktestResult(item_id=item_id, name=meta.name)

    # 4-hour buy limit cycle in intervals
    interval_seconds = {"5m": 300, "1h": 3600, "6h": 21600, "24h": 86400}
    secs = interval_seconds.get(timestep, 3600)
    cycle_intervals = max(1, 14400 // secs)  # 4h / interval

    i = 0
    while i < len(data) - 1:
        point = data[i]
        if point.avgLowPrice is None or point.avgHighPrice is None:
            i += 1
            continue

        buy_price = point.avgLowPrice
        sell_price = point.avgHighPrice

        if capital and buy_price * limit > capital:
            qty = capital // buy_price if buy_price > 0 else 0
        else:
            qty = limit

        if qty <= 0:
            i += 1
            continue

        profit_per = calculate_profit(buy_price, sell_price)
        tax_per = calculate_tax(sell_price)
        trade_profit = profit_per * qty
        trade_tax = tax_per * qty

        result.total_trades += 1
        result.total_profit += trade_profit
        result.total_tax_paid += trade_tax
        result.total_volume_traded += qty
        result.best_trade = max(result.best_trade, trade_profit)
        result.worst_trade = min(result.worst_trade, trade_profit)

        if trade_profit > 0:
            result.winning_trades += 1
        else:
            result.losing_trades += 1

        result.trade_log.append({
            "timestamp": point.timestamp,
            "buy": buy_price,
            "sell": sell_price,
            "qty": qty,
            "profit": trade_profit,
        })

        # Skip ahead by buy limit cycle
        i += cycle_intervals

    if result.total_trades > 0:
        result.avg_profit_per_trade = result.total_profit / result.total_trades

    return result
