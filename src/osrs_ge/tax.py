TAX_RATE = 0.01
TAX_CAP = 5_000_000


def calculate_tax(sell_price: int) -> int:
    return min(int(sell_price * TAX_RATE), TAX_CAP)


def calculate_profit(buy_price: int, sell_price: int) -> int:
    return sell_price - buy_price - calculate_tax(sell_price)
