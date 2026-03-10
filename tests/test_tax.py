from osrs_ge.tax import calculate_profit, calculate_tax


def test_tax_normal():
    assert calculate_tax(1000) == 10


def test_tax_cap():
    assert calculate_tax(600_000_000) == 5_000_000


def test_tax_zero():
    assert calculate_tax(0) == 0


def test_tax_low_value():
    assert calculate_tax(50) == 0


def test_profit_basic():
    profit = calculate_profit(100, 200)
    assert profit == 200 - 100 - calculate_tax(200)
    assert profit == 98


def test_profit_negative_margin():
    profit = calculate_profit(200, 150)
    assert profit < 0
