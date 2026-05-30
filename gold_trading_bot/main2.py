import MetaTrader5 as mt5
import pandas as pd
import time
from datetime import datetime
from config import MT5_LOGIN, MT5_PASSWORD, MT5_SERVER

# ================= SETTINGS ================= #

SYMBOL = "XAUUSDm"  # change if broker uses suffix
TIMEFRAME = mt5.TIMEFRAME_M1

LOT = 0.02
TP_POINTS = 50       # small scalp target
SL_POINTS = 100      # small protection

MAGIC = 999222

STUDY_SECONDS = 7
REST_SECONDS = 30

# ============================================ #

def log(msg):
    print(f"[{datetime.now().strftime('%H:%M:%S')}] {msg}")

# ================= CONNECT ================= #

log("Connecting to MT5...")

if not mt5.initialize():
    log(f"Initialize failed: {mt5.last_error()}")
    quit()

if not mt5.login(MT5_LOGIN, password=MT5_PASSWORD, server=MT5_SERVER):
    log(f"Login failed: {mt5.last_error()}")
    quit()

account = mt5.account_info()
log("====================================")
log("SCALP ENGINE STARTED")
log(f"Account: {account.login}")
log(f"Balance: {account.balance}")
log(f"Currency: {account.currency}")
log("====================================")

# ============================================ #

def get_candles():
    rates = mt5.copy_rates_from_pos(SYMBOL, TIMEFRAME, 0, 3)
    if rates is None:
        return None
    return pd.DataFrame(rates)

def analyze_direction(df):
    """
    Study last 3 candles direction
    """
    bullish = 0
    bearish = 0

    for i in range(len(df)):
        if df.iloc[i]["close"] > df.iloc[i]["open"]:
            bullish += 1
        elif df.iloc[i]["close"] < df.iloc[i]["open"]:
            bearish += 1

    if bullish >= 2:
        return "BUY"

    if bearish >= 2:
        return "SELL"

    return None

def place_trade(direction):

    symbol_info = mt5.symbol_info(SYMBOL)
    tick = mt5.symbol_info_tick(SYMBOL)

    if direction == "BUY":
        price = tick.ask
        sl = price - SL_POINTS * symbol_info.point
        tp = price + TP_POINTS * symbol_info.point
        order_type = mt5.ORDER_TYPE_BUY
    else:
        price = tick.bid
        sl = price + SL_POINTS * symbol_info.point
        tp = price - TP_POINTS * symbol_info.point
        order_type = mt5.ORDER_TYPE_SELL

    request = {
        "action": mt5.TRADE_ACTION_DEAL,
        "symbol": SYMBOL,
        "volume": LOT,
        "type": order_type,
        "price": price,
        "sl": sl,
        "tp": tp,
        "deviation": 20,
        "magic": MAGIC,
        "comment": "7SecScalp",
        "type_time": mt5.ORDER_TIME_GTC,
        "type_filling": mt5.ORDER_FILLING_IOC,
    }

    result = mt5.order_send(request)

    if result.retcode == mt5.TRADE_RETCODE_DONE:
        log(f"{direction} opened at {price}")
        return True
    else:
        log(f"Trade failed: {result.retcode}")
        return False

def monitor_trade():

    while True:
        positions = mt5.positions_get(symbol=SYMBOL)

        if positions is None or len(positions) == 0:
            return

        for pos in positions:
            if pos.magic == MAGIC:
                log(f"Floating Profit: {round(pos.profit,2)}")

                # Close immediately if small profit appears
                if pos.profit > 0.5:
                    close_position(pos)
                    return

        time.sleep(1)

def close_position(position):

    tick = mt5.symbol_info_tick(position.symbol)

    if position.type == 0:
        order_type = mt5.ORDER_TYPE_SELL
        price = tick.bid
    else:
        order_type = mt5.ORDER_TYPE_BUY
        price = tick.ask

    request = {
        "action": mt5.TRADE_ACTION_DEAL,
        "symbol": position.symbol,
        "volume": position.volume,
        "type": order_type,
        "position": position.ticket,
        "price": price,
        "deviation": 20,
        "magic": MAGIC,
        "comment": "CloseScalp",
        "type_time": mt5.ORDER_TIME_GTC,
        "type_filling": mt5.ORDER_FILLING_IOC,
    }

    mt5.order_send(request)
    log("Trade closed manually in profit")

# ================= MAIN LOOP ================= #

while True:

    log("Studying candles...")

    start_time = time.time()
    direction = None

    while time.time() - start_time < STUDY_SECONDS:

        df = get_candles()
        if df is not None:
            direction = analyze_direction(df)

        time.sleep(1)

    if direction:
        log(f"Direction detected: {direction}")
        opened = place_trade(direction)

        if opened:
            monitor_trade()

    else:
        log("No clear direction")

    log(f"Resting {REST_SECONDS} seconds...\n")
    time.sleep(REST_SECONDS)
