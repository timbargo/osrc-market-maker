from __future__ import annotations

import httpx

from osrs_ge.models import AveragePrice, ItemMapping, LatestPrice, TimeseriesPoint

BASE_URL = "https://prices.runescape.wiki/api/v1/osrs"
USER_AGENT = "osrc-ge-market-tool"


class GrandExchangeClient:
    def __init__(self, user_agent: str = USER_AGENT) -> None:
        self._http = httpx.AsyncClient(
            base_url=BASE_URL,
            headers={"User-Agent": user_agent},
            timeout=15.0,
        )
        self._mapping: list[ItemMapping] | None = None
        self._mapping_by_id: dict[int, ItemMapping] | None = None

    async def close(self) -> None:
        await self._http.aclose()

    async def __aenter__(self) -> GrandExchangeClient:
        return self

    async def __aexit__(self, *exc: object) -> None:
        await self.close()

    async def get_mapping(self) -> list[ItemMapping]:
        if self._mapping is None:
            resp = await self._http.get("/mapping")
            resp.raise_for_status()
            self._mapping = [ItemMapping(**item) for item in resp.json()]
            self._mapping_by_id = {item.id: item for item in self._mapping}
        return self._mapping

    async def get_mapping_by_id(self) -> dict[int, ItemMapping]:
        if self._mapping_by_id is None:
            await self.get_mapping()
        return self._mapping_by_id  # type: ignore[return-value]

    async def get_latest(self) -> dict[int, LatestPrice]:
        resp = await self._http.get("/latest")
        resp.raise_for_status()
        data = resp.json()["data"]
        return {int(k): LatestPrice(**v) for k, v in data.items()}

    async def get_5m(self) -> dict[int, AveragePrice]:
        resp = await self._http.get("/5m")
        resp.raise_for_status()
        data = resp.json()["data"]
        return {int(k): AveragePrice(**v) for k, v in data.items()}

    async def get_1h(self) -> dict[int, AveragePrice]:
        resp = await self._http.get("/1h")
        resp.raise_for_status()
        data = resp.json()["data"]
        return {int(k): AveragePrice(**v) for k, v in data.items()}

    async def get_timeseries(
        self, item_id: int, timestep: str = "1h"
    ) -> list[TimeseriesPoint]:
        resp = await self._http.get(
            "/timeseries", params={"id": item_id, "timestep": timestep}
        )
        resp.raise_for_status()
        data = resp.json()["data"]
        return [TimeseriesPoint(**point) for point in data]

    def get_item(self, item_id: int) -> ItemMapping | None:
        if self._mapping_by_id is None:
            return None
        return self._mapping_by_id.get(item_id)
