import MetaTrader5 as mt5
from datetime import datetime, timedelta


# =============================
# DAILY TRADE COUNT (BOT ONLY)
# =============================
def trades_today(magic=123456):
    today = datetime.now().date()
    start = datetime.combine(today, datetime.min.time())
    end = datetime.now()

    deals = mt5.history_deals_get(start, end)
    if deals is None:
        return 0

    # Count only bot trades
    count = 0
    for d in deals:
        if d.magic == magic and d.entry == mt5.DEAL_ENTRY_IN:
            count += 1

    return count


# =============================
# DAILY LOSS LIMIT (REALIZED)
# =============================
def daily_loss_exceeded(max_loss_percent):
    today = datetime.now().date()
    start = datetime.combine(today, datetime.min.time())
    end = datetime.now()

    deals = mt5.history_deals_get(start, end)
    account = mt5.account_info()

    if deals is None or account is None:
        return False

    profit_today = sum(d.profit for d in deals)
    loss_percent = abs(profit_today) / account.balance * 100

    return profit_today < 0 and loss_percent >= max_loss_percent


# =============================
# LOT SIZE CALC (XAUUSD SAFE)
# =============================
def calculate_lot(symbol, risk_percent, stop_loss_points):
    account = mt5.account_info()
    symbol_info = mt5.symbol_info(symbol)

    if account is None or symbol_info is None:
        return 0.01

    balance = account.balance
    risk_money = balance * (risk_percent / 100)

    # Tick calculations
    tick_value = symbol_info.trade_tick_value
    tick_size = symbol_info.trade_tick_size

    if tick_value <= 0 or tick_size <= 0:
        return 0.01

    loss_per_lot = (stop_loss_points / tick_size) * tick_value
    lot = risk_money / loss_per_lot

    # Broker limits
    lot = max(lot, symbol_info.volume_min)
    lot = min(lot, symbol_info.volume_max)

    return round(lot, 2)
