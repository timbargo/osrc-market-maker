from __future__ import annotations

import asyncio
import time
from pathlib import Path
from typing import AsyncGenerator

from litestar import Litestar, get
from litestar.contrib.jinja import JinjaTemplateEngine
from litestar.response import Template
from litestar.static_files import StaticFilesConfig
from litestar.template import TemplateConfig

from osrs_ge.analysis.alerts import Alert, detect_alerts
from osrs_ge.analysis.backtesting import backtest
from osrs_ge.analysis.flip_finder import FlipFilters, find_flips
from osrs_ge.analysis.trends import analyze_trends
from osrs_ge.api import GrandExchangeClient
from osrs_ge.models import FlipOpportunity

TEMPLATES_DIR = Path(__file__).parent / "templates"

_client: GrandExchangeClient | None = None
_previous_flips: list[FlipOpportunity] | None = None


async def get_client() -> GrandExchangeClient:
    global _client
    if _client is None:
        _client = GrandExchangeClient()
    return _client


@get("/")
async def index() -> Template:
    return Template(template_name="index.html")


@get("/api/flips")
async def api_flips(
    sort: str = "profit",
    limit: int = 5000,
    min_profit: int = 0,
    max_profit: int | None = None,
    min_roi: float = 0.0,
    max_roi: float | None = None,
    min_margin: int = 0,
    max_margin: int | None = None,
    min_volume: int = 0,
    max_volume: int | None = None,
    min_buy_volume: int = 0,
    max_buy_volume: int | None = None,
    min_sell_volume: int = 0,
    max_sell_volume: int | None = None,
    members: bool | None = None,
    name: str = "",
    min_buy: int = 0,
    max_buy: int | None = None,
    min_sell: int = 0,
    max_sell: int | None = None,
    min_limit: int = 0,
    max_limit: int | None = None,
    min_profit_per_limit: int = 0,
    max_profit_per_limit: int | None = None,
) -> list[dict]:
    global _previous_flips
    client = await get_client()
    filters = FlipFilters(
        min_profit=min_profit,
        min_roi=min_roi,
        min_margin=min_margin,
        min_volume=min_volume,
        max_buy_price=max_buy,
        members=members,
        max_stale_seconds=0,
    )
    # Any post-filter needs the full dataset, not just top N
    has_post_filters = any([
        name, min_buy, max_buy, min_sell, max_sell, max_margin, max_profit,
        max_roi, min_limit, max_limit, min_profit_per_limit, max_profit_per_limit,
        max_volume, min_buy_volume, max_buy_volume, min_sell_volume, max_sell_volume,
    ])
    fetch_limit = 0 if has_post_filters else limit
    flips = await find_flips(client, filters, sort_by=sort, limit=fetch_limit)

    if name:
        query = name.lower()
        flips = [f for f in flips if query in f.name.lower()]
    if min_buy > 0:
        flips = [f for f in flips if f.buy_price >= min_buy]
    if max_buy is not None:
        flips = [f for f in flips if f.buy_price <= max_buy]
    if min_sell > 0:
        flips = [f for f in flips if f.sell_price >= min_sell]
    if max_sell is not None:
        flips = [f for f in flips if f.sell_price <= max_sell]
    if max_margin is not None:
        flips = [f for f in flips if f.margin <= max_margin]
    if max_profit is not None:
        flips = [f for f in flips if f.profit <= max_profit]
    if max_roi is not None:
        flips = [f for f in flips if f.roi <= max_roi]
    if min_limit > 0:
        flips = [f for f in flips if f.buy_limit and f.buy_limit >= min_limit]
    if max_limit is not None:
        flips = [f for f in flips if f.buy_limit and f.buy_limit <= max_limit]
    if min_profit_per_limit > 0:
        flips = [f for f in flips if f.profit_per_limit and f.profit_per_limit >= min_profit_per_limit]
    if max_profit_per_limit is not None:
        flips = [f for f in flips if f.profit_per_limit and f.profit_per_limit <= max_profit_per_limit]
    if max_volume is not None:
        flips = [f for f in flips if f.volume and f.volume <= max_volume]
    if min_buy_volume > 0:
        flips = [f for f in flips if f.buy_volume and f.buy_volume >= min_buy_volume]
    if max_buy_volume is not None:
        flips = [f for f in flips if f.buy_volume and f.buy_volume <= max_buy_volume]
    if min_sell_volume > 0:
        flips = [f for f in flips if f.sell_volume and f.sell_volume >= min_sell_volume]
    if max_sell_volume is not None:
        flips = [f for f in flips if f.sell_volume and f.sell_volume <= max_sell_volume]

    flips = flips[:limit]
    _previous_flips = flips
    return [f.model_dump() for f in flips]


@get("/api/items/{item_id:int}")
async def api_item(item_id: int) -> dict:
    client = await get_client()
    mapping = await client.get_mapping_by_id()
    latest = await client.get_latest()

    meta = mapping.get(item_id)
    if not meta:
        return {"error": "Item not found"}

    price = latest.get(item_id)
    return {
        "item": meta.model_dump(),
        "price": price.model_dump() if price else None,
    }


@get("/api/history/{item_id:int}")
async def api_history(item_id: int, timestep: str = "1h") -> list[dict]:
    client = await get_client()
    data = await client.get_timeseries(item_id, timestep)
    return [p.model_dump() for p in data]


@get("/api/sparkline/{item_id:int}")
async def api_sparkline(item_id: int) -> dict:
    client = await get_client()
    data = await client.get_timeseries(item_id, "5m")
    recent = data[-24:] if len(data) >= 24 else data
    volumes = [
        (p.highPriceVolume or 0) + (p.lowPriceVolume or 0)
        for p in recent
    ]
    high_vols = [p.highPriceVolume or 0 for p in recent]
    low_vols = [p.lowPriceVolume or 0 for p in recent]
    timestamps = [p.timestamp for p in recent]
    return {
        "volumes": volumes,
        "high_volumes": high_vols,
        "low_volumes": low_vols,
        "timestamps": timestamps,
        "total": sum(volumes),
    }


@get("/api/trends/{item_id:int}")
async def api_trends(item_id: int, timestep: str = "1h") -> dict:
    client = await get_client()
    summary = await analyze_trends(client, item_id, timestep)
    if not summary:
        return {"error": "No data"}
    return {
        "item_id": summary.item_id,
        "name": summary.name,
        "avg_margin": summary.avg_margin,
        "margin_consistency": summary.margin_consistency,
        "avg_daily_volume": summary.avg_daily_volume,
        "price_volatility": summary.price_volatility,
        "best_hours": summary.best_hours,
    }


@get("/api/backtest/{item_id:int}")
async def api_backtest(item_id: int, timestep: str = "1h") -> dict:
    client = await get_client()
    result = await backtest(client, item_id, timestep=timestep)
    if not result:
        return {"error": "No data"}
    return {
        "item_id": result.item_id,
        "name": result.name,
        "total_profit": result.total_profit,
        "total_trades": result.total_trades,
        "winning_trades": result.winning_trades,
        "losing_trades": result.losing_trades,
        "total_tax_paid": result.total_tax_paid,
        "avg_profit_per_trade": result.avg_profit_per_trade,
    }


@get("/api/avg1h")
async def api_avg1h(ids: str = "") -> dict:
    if not ids:
        return {}
    item_ids = [int(x) for x in ids.split(",") if x.strip().isdigit()]
    client = await get_client()

    async def fetch_avg(item_id: int) -> tuple[int, dict | None]:
        try:
            data = await client.get_timeseries(item_id, "1h")
            recent = data[-1:] if data else []
            if not recent:
                return item_id, None
            highs = [p.avgHighPrice for p in recent if p.avgHighPrice is not None]
            lows = [p.avgLowPrice for p in recent if p.avgLowPrice is not None]
            return item_id, {
                "avg_high": int(sum(highs) / len(highs)) if highs else None,
                "avg_low": int(sum(lows) / len(lows)) if lows else None,
            }
        except Exception:
            return item_id, None

    results = await asyncio.gather(*[fetch_avg(iid) for iid in item_ids])
    return {str(item_id): data for item_id, data in results if data is not None}


@get("/api/alerts")
async def api_alerts(
    sort: str = "profit",
    limit: int = 50,
) -> list[dict]:
    global _previous_flips
    client = await get_client()
    flips = await find_flips(client, FlipFilters(), sort_by=sort, limit=limit)
    alerts = detect_alerts(flips, _previous_flips)
    _previous_flips = flips
    return [
        {
            "item_name": a.item_name,
            "item_id": a.item_id,
            "type": a.alert_type,
            "message": a.message,
            "severity": a.severity,
        }
        for a in alerts
    ]


@get("/partials/flips")
async def partial_flips(
    sort: str = "profit",
    limit: int = 25,
) -> Template:
    client = await get_client()
    flips = await find_flips(client, FlipFilters(), sort_by=sort, limit=limit)
    return Template(template_name="partials/flips_table.html", context={"flips": flips})


async def on_shutdown() -> None:
    global _client
    if _client:
        await _client.close()
        _client = None


app = Litestar(
    route_handlers=[
        index,
        api_flips,
        api_item,
        api_history,
        api_sparkline,
        api_avg1h,
        api_trends,
        api_backtest,
        api_alerts,
        partial_flips,
    ],
    template_config=TemplateConfig(
        directory=TEMPLATES_DIR,
        engine=JinjaTemplateEngine,
    ),
    on_shutdown=[on_shutdown],
)
