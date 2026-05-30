import MetaTrader5 as mt5
from datetime import datetime, date

def trades_today():
    start = datetime.combine(date.today(), datetime.min.time())
    deals = mt5.history_deals_get(start, datetime.now())
    return len(deals) if deals else 0

def daily_loss_exceeded(max_loss_percent):
    acc = mt5.account_info()
    loss = (acc.balance - acc.equity) / acc.balance * 100
    return loss >= max_loss_percent
