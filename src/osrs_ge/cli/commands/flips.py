from __future__ import annotations

import asyncio
from typing import Annotated, Optional

import typer
from rich.console import Console
from rich.table import Table

from osrs_ge.analysis.flip_finder import FlipFilters, find_flips
from osrs_ge.api import GrandExchangeClient

app = typer.Typer()
console = Console()


@app.command()
def flips(
    min_margin: Annotated[int, typer.Option(help="Minimum margin in gp")] = 0,
    min_roi: Annotated[float, typer.Option(help="Minimum ROI (e.g. 0.05 = 5%)")] = 0.0,
    min_volume: Annotated[int, typer.Option(help="Minimum 5m volume")] = 0,
    min_profit: Annotated[int, typer.Option(help="Minimum profit per flip")] = 0,
    max_buy: Annotated[Optional[int], typer.Option(help="Max buy price")] = None,
    members: Annotated[Optional[bool], typer.Option(help="Filter members items")] = None,
    sort: Annotated[str, typer.Option(help="Sort by: profit, roi, margin, volume, profit_per_limit")] = "profit",
    limit: Annotated[int, typer.Option(help="Number of results")] = 25,
) -> None:
    """Find the best flip opportunities on the Grand Exchange."""
    asyncio.run(_flips(min_margin, min_roi, min_volume, min_profit, max_buy, members, sort, limit))


async def _flips(
    min_margin: int,
    min_roi: float,
    min_volume: int,
    min_profit: int,
    max_buy: int | None,
    members: bool | None,
    sort: str,
    limit: int,
) -> None:
    filters = FlipFilters(
        min_margin=min_margin,
        min_roi=min_roi,
        min_volume=min_volume,
        min_profit=min_profit,
        max_buy_price=max_buy,
        members=members,
    )
    async with GrandExchangeClient() as client:
        with console.status("Fetching GE data..."):
            opportunities = await find_flips(client, filters, sort_by=sort, limit=limit)

    if not opportunities:
        console.print("[yellow]No flip opportunities found with current filters.[/yellow]")
        return

    table = Table(title=f"Top {len(opportunities)} Flip Opportunities (sorted by {sort})")
    table.add_column("Item", style="cyan", no_wrap=True)
    table.add_column("Buy", justify="right", style="green")
    table.add_column("Sell", justify="right", style="red")
    table.add_column("Margin", justify="right")
    table.add_column("Tax", justify="right", style="dim")
    table.add_column("Profit", justify="right", style="bold green")
    table.add_column("ROI", justify="right", style="magenta")
    table.add_column("Limit", justify="right")
    table.add_column("Profit/Limit", justify="right", style="bold yellow")
    table.add_column("Vol(5m)", justify="right", style="dim")

    for f in opportunities:
        table.add_row(
            f.name,
            f"{f.buy_price:,}",
            f"{f.sell_price:,}",
            f"{f.margin:,}",
            f"{f.tax:,}",
            f"{f.profit:,}",
            f"{f.roi:.1%}",
            f"{f.buy_limit:,}" if f.buy_limit else "-",
            f"{f.profit_per_limit:,}" if f.profit_per_limit else "-",
            f"{f.volume:,}" if f.volume else "-",
        )

    console.print(table)
