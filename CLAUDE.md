# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

OSRS Grand Exchange market-making and flip-finding tool. It fetches real-time price data from the RuneScape Wiki API (`https://prices.runescape.wiki/api/v1/osrs`) and surfaces profitable buy/sell opportunities.

## Commands

### Setup
```bash
uv sync                        # Install core deps
uv sync --extra web            # Include Litestar web server deps
uv sync --group dev            # Include dev/test deps
```

### CLI
```bash
uv run ge flips                # Find flip opportunities
uv run ge info <item_name>     # Item price info
uv run ge watch                # Watch mode (live updates)
uv run ge history <item_id>    # Price history
uv run ge consistent           # Consistently profitable items
uv run ge backtest <item_id>   # Backtest a flip strategy
```

### Web UI
```bash
uv run python run_web.py       # Start Litestar server at http://127.0.0.1:8000
```

### Tests
```bash
uv run pytest                  # Run all tests
uv run pytest tests/test_tax.py  # Run a single test file
```

### Linting
```bash
uv run ruff check src tests
uv run ruff format src tests
```

## Architecture

```
src/osrs_ge/
  api.py          # GrandExchangeClient (async httpx) — wraps /mapping, /latest, /5m, /1h, /timeseries
  models.py       # Pydantic models: ItemMapping, LatestPrice, AveragePrice, TimeseriesPoint, FlipOpportunity
  tax.py          # GE tax logic (1% capped at 5M gp)
  db.py           # aiosqlite Database — stores price_snapshots + item_mapping locally (~/.osrs_ge/prices.db)
  analysis/
    flip_finder.py  # find_flips() — main engine, cross-references latest prices with 5m averages
    trends.py       # analyze_trends() — margin consistency, volatility, best trading hours
    backtesting.py  # backtest() — simulates historical trades from timeseries data
    alerts.py       # detect_alerts() — compares current vs. previous flip list to surface changes
  cli/
    app.py          # Typer app entry point (registered as `ge` script)
    commands/       # One file per CLI command: flips, info, watch, history
  web/
    app.py          # Litestar app — REST API endpoints + Jinja2 HTML templates
    templates/      # index.html + partials/flips_table.html (HTMX partials)
```

### Key data flow

1. `GrandExchangeClient` fetches live data from the RuneScape Wiki API (no auth required, but `User-Agent` header is required by the API).
2. `find_flips()` in `analysis/flip_finder.py` is the core algorithm: it joins `/latest` prices with `/5m` volume data, applies `FlipFilters`, and sorts by configurable key.
3. The CLI commands and the web API both call `find_flips()` directly — no persistence is required for the flip finder.
4. `db.py` is used only by the `watch` and `history` commands for local price snapshot storage.
5. The web app (`web/app.py`) caches the `GrandExchangeClient` as a module-level singleton and exposes REST endpoints consumed by the frontend via `fetch`.

### Tax model
GE tax is 1% of sell price, capped at 5,000,000 gp. `profit = sell_price - buy_price - tax(sell_price)`.
