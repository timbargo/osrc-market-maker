from __future__ import annotations

import asyncio
import time
from typing import Annotated

import typer
from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from osrs_ge.api import GrandExchangeClient
from osrs_ge.tax import calculate_profit, calculate_tax

app = typer.Typer()
console = Console()


@app.command()
def info(
    item: Annotated[str, typer.Argument(help="Item name or ID to look up")],
) -> None:
    """Show detailed info for a single item."""
    asyncio.run(_info(item))


async def _info(item: str) -> None:
    async with GrandExchangeClient() as client:
        with console.status("Fetching data..."):
            mapping = await client.get_mapping_by_id()
            latest = await client.get_latest()
            avg_5m = await client.get_5m()
            avg_1h = await client.get_1h()

        # Resolve item by ID or name
        if item.isdigit():
            item_id = int(item)
            meta = mapping.get(item_id)
        else:
            query = item.lower()
            matches = [m for m in mapping.values() if query in m.name.lower()]
            if not matches:
                console.print(f"[red]No item found matching '{item}'[/red]")
                return
            if len(matches) > 1:
                exact = [m for m in matches if m.name.lower() == query]
                if exact:
                    matches = exact
            if len(matches) > 1:
                console.print(f"[yellow]Multiple matches:[/yellow]")
                for m in matches[:15]:
                    console.print(f"  {m.id}: {m.name}")
                return
            meta = matches[0]
            item_id = meta.id

        if meta is None:
            console.print(f"[red]Item ID {item_id} not found[/red]")
            return

        price = latest.get(item_id)
        vol_5m = avg_5m.get(item_id)
        vol_1h = avg_1h.get(item_id)

        now = int(time.time())

        lines: list[str] = [
            f"[bold cyan]{meta.name}[/bold cyan] (ID: {meta.id})",
            f"Members: {'Yes' if meta.members else 'No'}  |  Buy limit: {meta.limit or '?'}",
            f"High alch: {meta.highalch:,}" if meta.highalch else "High alch: -",
        ]

        if price and price.high is not None and price.low is not None:
            tax = calculate_tax(price.high)
            profit = calculate_profit(price.low, price.high)
            roi = profit / price.low if price.low > 0 else 0
            high_age = now - price.highTime if price.highTime else None
            low_age = now - price.lowTime if price.lowTime else None

            lines.append("")
            lines.append(f"[green]Buy (low):[/green]  {price.low:,} gp  ({_age(low_age)} ago)")
            lines.append(f"[red]Sell (high):[/red] {price.high:,} gp  ({_age(high_age)} ago)")
            lines.append(f"Margin: {price.high - price.low:,}  |  Tax: {tax:,}  |  Profit: {profit:,}")
            lines.append(f"ROI: {roi:.2%}")
            if meta.limit:
                lines.append(f"Profit per limit cycle: {profit * meta.limit:,} gp")
        elif price:
            lines.append("\n[yellow]Incomplete price data[/yellow]")
        else:
            lines.append("\n[red]No price data available[/red]")

        if vol_5m:
            bv = vol_5m.highPriceVolume or 0
            sv = vol_5m.lowPriceVolume or 0
            lines.append(f"\n[dim]5m volume — buy: {bv:,}  sell: {sv:,}[/dim]")
        if vol_1h:
            bv = vol_1h.highPriceVolume or 0
            sv = vol_1h.lowPriceVolume or 0
            lines.append(f"[dim]1h volume — buy: {bv:,}  sell: {sv:,}[/dim]")

        console.print(Panel("\n".join(lines), title="Item Info"))


def _age(seconds: int | None) -> str:
    if seconds is None:
        return "?"
    if seconds < 60:
        return f"{seconds}s"
    if seconds < 3600:
        return f"{seconds // 60}m"
    return f"{seconds // 3600}h {(seconds % 3600) // 60}m"
