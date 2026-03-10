from __future__ import annotations

import json
from pathlib import Path

import aiosqlite

DEFAULT_DB_PATH = Path.home() / ".osrs_ge" / "prices.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS price_snapshots (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    item_id INTEGER NOT NULL,
    high INTEGER,
    low INTEGER,
    high_time INTEGER,
    low_time INTEGER,
    snapshot_time INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_snapshots_item_time ON price_snapshots(item_id, snapshot_time);

CREATE TABLE IF NOT EXISTS item_mapping (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    members INTEGER NOT NULL DEFAULT 0,
    lowalch INTEGER,
    highalch INTEGER,
    buy_limit INTEGER,
    examine TEXT
);
"""


class Database:
    def __init__(self, path: Path = DEFAULT_DB_PATH) -> None:
        self.path = path
        self._db: aiosqlite.Connection | None = None

    async def connect(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._db = await aiosqlite.connect(self.path)
        self._db.row_factory = aiosqlite.Row
        await self._db.executescript(SCHEMA)

    async def close(self) -> None:
        if self._db:
            await self._db.close()

    async def __aenter__(self) -> Database:
        await self.connect()
        return self

    async def __aexit__(self, *exc: object) -> None:
        await self.close()

    async def store_snapshot(
        self,
        item_id: int,
        high: int | None,
        low: int | None,
        high_time: int | None,
        low_time: int | None,
        snapshot_time: int,
    ) -> None:
        assert self._db
        await self._db.execute(
            "INSERT INTO price_snapshots (item_id, high, low, high_time, low_time, snapshot_time) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (item_id, high, low, high_time, low_time, snapshot_time),
        )

    async def store_snapshots_bulk(
        self,
        rows: list[tuple[int, int | None, int | None, int | None, int | None, int]],
    ) -> None:
        assert self._db
        await self._db.executemany(
            "INSERT INTO price_snapshots (item_id, high, low, high_time, low_time, snapshot_time) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            rows,
        )
        await self._db.commit()

    async def store_mapping(self, items: list[dict]) -> None:
        assert self._db
        await self._db.executemany(
            "INSERT OR REPLACE INTO item_mapping (id, name, members, lowalch, highalch, buy_limit, examine) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            [
                (
                    i["id"],
                    i["name"],
                    int(i.get("members", False)),
                    i.get("lowalch"),
                    i.get("highalch"),
                    i.get("limit"),
                    i.get("examine"),
                )
                for i in items
            ],
        )
        await self._db.commit()

    async def get_recent_snapshots(
        self, item_id: int, limit: int = 100
    ) -> list[aiosqlite.Row]:
        assert self._db
        cursor = await self._db.execute(
            "SELECT * FROM price_snapshots WHERE item_id = ? ORDER BY snapshot_time DESC LIMIT ?",
            (item_id, limit),
        )
        return await cursor.fetchall()

    async def get_previous_snapshot_time(self) -> int | None:
        assert self._db
        cursor = await self._db.execute(
            "SELECT MAX(snapshot_time) as t FROM price_snapshots"
        )
        row = await cursor.fetchone()
        return row["t"] if row else None
