from __future__ import annotations

import asyncio
from typing import Annotated, Optional

import typer
from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from osrs_ge.analysis.backtesting import backtest
from osrs_ge.analysis.flip_finder import FlipFilters, find_flips
from osrs_ge.analysis.trends import TrendSummary, analyze_trends, find_consistent_flips
from osrs_ge.api import GrandExchangeClient

app = typer.Typer()
console = Console()


@app.command()
def history(
    item_id: Annotated[int, typer.Argument(help="Item ID")],
    timestep: Annotated[str, typer.Option(help="Timestep: 5m, 1h, 6h, 24h")] = "1h",
) -> None:
    """Show trend analysis for an item."""
    asyncio.run(_history(item_id, timestep))


async def _history(item_id: int, timestep: str) -> None:
    async with GrandExchangeClient() as client:
        with console.status("Analyzing trends..."):
            summary = await analyze_trends(client, item_id, timestep)

    if not summary:
        console.print("[red]No data available for this item.[/red]")
        return

    lines = [
        f"[bold cyan]{summary.name}[/bold cyan] (ID: {summary.item_id})",
        f"Avg margin: {summary.avg_margin:,.0f} gp",
        f"Margin consistency: {summary.margin_consistency:.0%}",
        f"Avg daily volume: {summary.avg_daily_volume:,.0f}",
        f"Price volatility: {summary.price_volatility:.2%}",
        f"Best hours (UTC): {', '.join(f'{h}:00' for h in summary.best_hours)}",
    ]
    console.print(Panel("\n".join(lines), title="Trend Analysis"))


@app.command()
def consistent(
    limit: Annotated[int, typer.Option(help="Number of top flips to check")] = 50,
    min_consistency: Annotated[float, typer.Option(help="Minimum consistency %")] = 0.6,
    top: Annotated[int, typer.Option(help="Number of results to show")] = 15,
) -> None:
    """Find items with the most consistent flip margins."""
    asyncio.run(_consistent(limit, min_consistency, top))


async def _consistent(limit: int, min_consistency: float, top: int) -> None:
    async with GrandExchangeClient() as client:
        with console.status("Fetching current flips..."):
            flips = await find_flips(client, FlipFilters(), sort_by="profit", limit=limit)

        item_ids = [f.item_id for f in flips]

        with console.status(f"Analyzing {len(item_ids)} items..."):
            results = await find_consistent_flips(
                client, item_ids, min_consistency=min_consistency
            )

    if not results:
        console.print("[yellow]No consistently profitable items found.[/yellow]")
        return

    table = Table(title="Most Consistent Flips")
    table.add_column("Item", style="cyan")
    table.add_column("Consistency", justify="right", style="green")
    table.add_column("Avg Margin", justify="right")
    table.add_column("Daily Vol", justify="right", style="dim")
    table.add_column("Volatility", justify="right")
    table.add_column("Best Hours", style="magenta")

    for s in results[:top]:
        table.add_row(
            s.name,
            f"{s.margin_consistency:.0%}",
            f"{s.avg_margin:,.0f}",
            f"{s.avg_daily_volume:,.0f}",
            f"{s.price_volatility:.2%}",
            ", ".join(f"{h}:00" for h in s.best_hours),
        )

    console.print(table)


@app.command(name="backtest")
def backtest_cmd(
    item_id: Annotated[int, typer.Argument(help="Item ID to backtest")],
    timestep: Annotated[str, typer.Option(help="Timestep: 5m, 1h, 6h, 24h")] = "1h",
    capital: Annotated[Optional[int], typer.Option(help="Starting capital")] = None,
) -> None:
    """Backtest flipping an item using historical data."""
    asyncio.run(_backtest(item_id, timestep, capital))


async def _backtest(item_id: int, timestep: str, capital: int | None) -> None:
    async with GrandExchangeClient() as client:
        with console.status("Running backtest..."):
            result = await backtest(client, item_id, timestep=timestep, capital=capital)

    if not result:
        console.print("[red]No data available for backtesting.[/red]")
        return

    win_rate = (
        result.winning_trades / result.total_trades * 100
        if result.total_trades
        else 0
    )

    lines = [
        f"[bold cyan]{result.name}[/bold cyan] (ID: {result.item_id})",
        f"",
        f"Total trades: {result.total_trades}",
        f"Win rate: {win_rate:.0f}%  ({result.winning_trades}W / {result.losing_trades}L)",
        f"Total profit: [bold green]{result.total_profit:,}[/bold green] gp",
        f"Total tax paid: {result.total_tax_paid:,} gp",
        f"Avg profit/trade: {result.avg_profit_per_trade:,.0f} gp",
        f"Best trade: {result.best_trade:,} gp",
        f"Worst trade: {result.worst_trade:,} gp",
        f"Volume traded: {result.total_volume_traded:,} items",
    ]
    console.print(Panel("\n".join(lines), title="Backtest Results"))
