from __future__ import annotations

import asyncio
import time
from typing import Annotated

import typer
from rich.console import Console
from rich.live import Live
from rich.table import Table

from osrs_ge.analysis.alerts import detect_alerts
from osrs_ge.analysis.flip_finder import FlipFilters, find_flips
from osrs_ge.api import GrandExchangeClient
from osrs_ge.db import Database
from osrs_ge.models import FlipOpportunity

app = typer.Typer()
console = Console()


def _build_table(flips: list[FlipOpportunity], updated: str) -> Table:
    table = Table(title=f"GE Watch — {updated}")
    table.add_column("Item", style="cyan", no_wrap=True)
    table.add_column("Buy", justify="right", style="green")
    table.add_column("Sell", justify="right", style="red")
    table.add_column("Profit", justify="right", style="bold green")
    table.add_column("ROI", justify="right", style="magenta")
    table.add_column("Limit", justify="right")
    table.add_column("Profit/Limit", justify="right", style="bold yellow")
    table.add_column("Vol(5m)", justify="right", style="dim")

    for f in flips:
        table.add_row(
            f.name,
            f"{f.buy_price:,}",
            f"{f.sell_price:,}",
            f"{f.profit:,}",
            f"{f.roi:.1%}",
            f"{f.buy_limit:,}" if f.buy_limit else "-",
            f"{f.profit_per_limit:,}" if f.profit_per_limit else "-",
            f"{f.volume:,}" if f.volume else "-",
        )
    return table


@app.command()
def watch(
    interval: Annotated[int, typer.Option(help="Refresh interval in seconds")] = 30,
    limit: Annotated[int, typer.Option(help="Number of results")] = 20,
    min_profit: Annotated[int, typer.Option(help="Minimum profit")] = 0,
    sort: Annotated[str, typer.Option(help="Sort by field")] = "profit",
    store: Annotated[bool, typer.Option(help="Store snapshots to SQLite")] = True,
) -> None:
    """Live-updating flip dashboard."""
    asyncio.run(_watch(interval, limit, min_profit, sort, store))


async def _watch(
    interval: int,
    limit: int,
    min_profit: int,
    sort: str,
    store: bool,
) -> None:
    filters = FlipFilters(min_profit=min_profit)
    db: Database | None = None
    if store:
        db = Database()
        await db.connect()

    previous: list[FlipOpportunity] | None = None

    async with GrandExchangeClient() as client:
        with Live(console=console, refresh_per_second=1) as live:
            try:
                while True:
                    now = int(time.time())
                    flips = await find_flips(client, filters, sort_by=sort, limit=limit)

                    ts = time.strftime("%H:%M:%S")
                    table = _build_table(flips, ts)
                    live.update(table)

                    alerts = detect_alerts(flips, previous)
                    for alert in alerts:
                        severity_style = {
                            "critical": "bold red",
                            "warning": "yellow",
                            "info": "dim",
                        }
                        style = severity_style.get(alert.severity, "dim")
                        console.print(
                            f"[{style}][{alert.alert_type}] {alert.item_name}: {alert.message}[/{style}]"
                        )

                    if db and flips:
                        latest = await client.get_latest()
                        rows = [
                            (item_id, p.high, p.low, p.highTime, p.lowTime, now)
                            for item_id, p in latest.items()
                            if p.high is not None or p.low is not None
                        ]
                        await db.store_snapshots_bulk(rows)

                    previous = flips
                    await asyncio.sleep(interval)
            except KeyboardInterrupt:
                pass
            finally:
                if db:
                    await db.close()
