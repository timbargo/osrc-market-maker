from osrs_ge.models import FlipOpportunity, ItemMapping, LatestPrice, AveragePrice, TimeseriesPoint


def test_item_mapping():
    item = ItemMapping(id=4151, name="Abyssal whip", members=True, limit=70, highalch=72000)
    assert item.id == 4151
    assert item.members is True
    assert item.limit == 70


def test_item_mapping_defaults():
    item = ItemMapping(id=1, name="Test")
    assert item.members is False
    assert item.limit is None
    assert item.value == 0


def test_latest_price():
    price = LatestPrice(high=1000, highTime=1700000000, low=900, lowTime=1700000000)
    assert price.high == 1000
    assert price.low == 900


def test_latest_price_nulls():
    price = LatestPrice()
    assert price.high is None
    assert price.low is None


def test_average_price():
    avg = AveragePrice(avgHighPrice=500, highPriceVolume=100, avgLowPrice=450, lowPriceVolume=80)
    assert avg.avgHighPrice == 500
    assert avg.lowPriceVolume == 80


def test_timeseries_point():
    p = TimeseriesPoint(timestamp=1700000000, avgHighPrice=100, avgLowPrice=90)
    assert p.timestamp == 1700000000


def test_flip_opportunity():
    flip = FlipOpportunity(
        item_id=4151,
        name="Abyssal whip",
        buy_price=900,
        sell_price=1000,
        margin=100,
        tax=10,
        profit=90,
        roi=0.1,
        buy_limit=70,
        profit_per_limit=6300,
    )
    assert flip.profit == 90
    assert flip.roi == 0.1
