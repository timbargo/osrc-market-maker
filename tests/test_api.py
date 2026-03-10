import pytest

from osrs_ge.api import GrandExchangeClient


@pytest.mark.asyncio
async def test_client_context_manager():
    async with GrandExchangeClient() as client:
        assert client._mapping is None
        assert client._http is not None


@pytest.mark.asyncio
async def test_get_item_before_mapping():
    async with GrandExchangeClient() as client:
        assert client.get_item(4151) is None
