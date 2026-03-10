import time

from osrs_ge.analysis.flip_finder import FlipFilters
from osrs_ge.models import FlipOpportunity
from osrs_ge.tax import calculate_profit, calculate_tax


def test_flip_filters_defaults():
    f = FlipFilters()
    assert f.min_margin == 0
    assert f.min_roi == 0.0
    assert f.max_stale_seconds == 0


def test_flip_opportunity_calculation():
    buy = 1_000_000
    sell = 1_100_000
    tax = calculate_tax(sell)
    profit = calculate_profit(buy, sell)

    assert tax == 11000
    assert profit == 89000

    roi = profit / buy
    assert abs(roi - 0.089) < 0.001

    buy_limit = 70
    profit_per_limit = profit * buy_limit
    assert profit_per_limit == 6_230_000


def test_flip_filters_members():
    f = FlipFilters(members=True)
    assert f.members is True

    f2 = FlipFilters(members=False)
    assert f2.members is False


def test_flip_filters_max_buy():
    f = FlipFilters(max_buy_price=500_000)
    assert f.max_buy_price == 500_000
