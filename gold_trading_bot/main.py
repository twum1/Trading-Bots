import time
import logging
import MetaTrader5 as mt5
from datetime import datetime

from ai_engine import ai_score_setup, update_ai_memory

from mt5_connector import connect, shutdown, place_order, market_is_open
from config import (
    MT5_LOGIN,
    MT5_PASSWORD,
    MT5_SERVER,
    SYMBOLS,
    MAX_TRADES_PER_DAY,
    MAX_DAILY_LOSS_PERCENT,
    MAX_SPREAD,
)
from strategy import (
    get_rates,
    trend_direction,
    entry_signal,
    atr,
    alexg_market_structure,
)
from risk_manager import trades_today, daily_loss_exceeded
from control_switch import trading_allowed
from news_filter import news_block


# =============================
# SETTINGS
# =============================
BASE_LOT = 0.01
MAX_LOT = 0.10

ATR_MULTIPLIER_SL = 1.2
ATR_MULTIPLIER_TP = 0.8

PARTIAL_CLOSE_PROFIT = 10
BREAK_EVEN_PROFIT = 15
TRAILING_ATR_MULTIPLIER = 0.6

PROFIT_COMPOUND_FACTOR = 1.2
MAX_OPEN_TRADES = 6

EMA_PERIOD = 20
PULLBACK_ATR_DISTANCE = 0.5
REENTRY_COOLDOWN = 180

CRYPTO_SYMBOLS = ["BTCUSDm", "BTCJPYm", "ETHUSDm", "COMPUSDm"]

LOSS_MEMORY = {}
MAX_CONSECUTIVE_LOSSES = 3
COOLDOWN_AFTER_LOSS = 300
M5_CANDLE_FILTER = 3

logging.basicConfig(
    filename="bot.log",
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
)


# =============================
# SESSION
# =============================
def session_allowed():
    hour = datetime.utcnow().hour
    return (7 <= hour <= 11) or (12 <= hour <= 19)


# =============================
# SPREAD
# =============================
def show_spread(symbol):
    tick = mt5.symbol_info_tick(symbol)
    if not tick:
        return None
    return abs(tick.ask - tick.bid)


# =============================
# H1 CONFIRMATION
# =============================
def h1_candle_confirmed(df_h1, trend):
    if df_h1 is None or len(df_h1) < 2:
        return False

    last = df_h1.iloc[-1]
    if trend == "BUY":
        return last["close"] > last["open"]
    elif trend == "SELL":
        return last["close"] < last["open"]
    return False


# =============================
# POSITION MANAGEMENT
# =============================
def manage_positions(symbol):
    positions = mt5.positions_get(symbol=symbol)
    if not positions:
        return

    tick = mt5.symbol_info_tick(symbol)
    if not tick:
        return

    df_m5 = get_rates(symbol, "M5")
    if df_m5 is None:
        return

    current_atr = atr(df_m5).iloc[-1]

    for p in positions:
        profit = p.profit
        direction = "BUY" if p.type == mt5.ORDER_TYPE_BUY else "SELL"

        # === AI LEARNING (only meaningful if trade closes in real implementation)
        update_ai_memory(symbol, direction, profit)

        new_sl = p.sl

        # Partial close
        if profit >= PARTIAL_CLOSE_PROFIT and p.volume > BASE_LOT:
            close_volume = round(p.volume / 2, 2)
            close_type = mt5.ORDER_TYPE_SELL if p.type == mt5.ORDER_TYPE_BUY else mt5.ORDER_TYPE_BUY
            price = tick.bid if close_type == mt5.ORDER_TYPE_SELL else tick.ask

            mt5.order_send({
                "action": mt5.TRADE_ACTION_DEAL,
                "symbol": symbol,
                "volume": close_volume,
                "type": close_type,
                "price": price,
                "position": p.ticket,
                "deviation": 20,
                "magic": 123456,
                "comment": "Partial close",
            })

        # Break-even
        if profit >= BREAK_EVEN_PROFIT:
            new_sl = p.price_open

        # Trailing
        if profit > BREAK_EVEN_PROFIT and current_atr > 0:
            if p.type == mt5.ORDER_TYPE_BUY:
                new_sl = max(new_sl, tick.bid - current_atr * TRAILING_ATR_MULTIPLIER)
            else:
                new_sl = min(new_sl, tick.ask + current_atr * TRAILING_ATR_MULTIPLIER)

        if new_sl != p.sl:
            mt5.order_send({
                "action": mt5.TRADE_ACTION_SLTP,
                "position": p.ticket,
                "sl": new_sl,
                "tp": p.tp,
            })


# =============================
# MAIN LOOP
# =============================
def main():
    if not connect(MT5_LOGIN, MT5_PASSWORD, MT5_SERVER):
        logging.error("MT5 connection failed")
        return

    logging.info("BOT STARTED — ALEXG + AI ENABLED")

    last_lot = BASE_LOT

    while True:
        for symbol in SYMBOLS:
            logging.info(f"=== CHECKING {symbol} ===")


            if not trading_allowed():
                logging.info(f"{symbol} blocked — trading switch OFF")
                continue

            news_active = False  # TEMP DISABLE NEWS


            if symbol not in CRYPTO_SYMBOLS:
                if not market_is_open(symbol) or not session_allowed():
                    logging.info(f"{symbol} blocked — market closed")
                    continue
                if news_active:
                    logging.info(f"{symbol} blocked — news filter")
                    continue

            if trades_today() >= MAX_TRADES_PER_DAY:
                logging.info("Blocked — daily trade limit reached")
                continue

            if daily_loss_exceeded(MAX_DAILY_LOSS_PERCENT):
                shutdown()
                return

            spread = show_spread(symbol)
            if spread is None or spread > MAX_SPREAD:
                continue

            open_positions = mt5.positions_get(symbol=symbol)
            if open_positions and len(open_positions) >= MAX_OPEN_TRADES:
                manage_positions(symbol)
                continue

            df_m15 = get_rates(symbol, "M15")
            df_h1 = get_rates(symbol, "H1")
            df_m5 = get_rates(symbol, "M5")

            if df_m15 is None or df_h1 is None or df_m5 is None:
                continue

            ms_trend, bos, choch = alexg_market_structure(df_m15)

            if not ms_trend or choch:
                logging.info(f"{symbol} blocked — no market structure")
                ms_trend = trend_direction(df_h1)
                #manage_positions(symbol)
                continue

            if not h1_candle_confirmed(df_h1, ms_trend):
                logging.info(f"{symbol} blocked — H1 not confirmed")
                continue

            signal = entry_signal(df_m5, ms_trend)

            if not signal:
                continue

            # =============================
            # AI SCORE
            # =============================
            ai_score = ai_score_setup(
                symbol=symbol,
                direction=signal,
                bos=bos,
                choch=choch,
                news_active=news_active
            )

            logging.info(f"{symbol} AI SCORE → {ai_score}")

            if ai_score < 0.46:   # lowered threshold
                logging.info(f"{symbol} blocked — AI rejected ({ai_score})")
                continue

            # =============================
            # ATR & ORDER
            # =============================
            current_atr = atr(df_m5).iloc[-1]
            if current_atr <= 0:
                continue

            price = df_m5["close"].iloc[-1]
            lot = min(round(last_lot, 2), MAX_LOT)

            # Dynamic TP scaling
            tp_multiplier = ATR_MULTIPLIER_TP
            if ai_score > 0.75:
                tp_multiplier *= 1.5
            elif ai_score > 0.65:
                tp_multiplier *= 1.2

            if signal == "BUY":
                sl = price - current_atr * ATR_MULTIPLIER_SL
                tp = price + current_atr * tp_multiplier
            else:
                sl = price + current_atr * ATR_MULTIPLIER_SL
                tp = price - current_atr * tp_multiplier

            result = place_order(symbol, signal, lot, sl, tp)
            logging.info(f"{symbol} ORDER SENT | {signal} | lot={lot} | {result}")

            if result and hasattr(result, "retcode") and result.retcode == 10009:
                last_lot = min(last_lot * PROFIT_COMPOUND_FACTOR, MAX_LOT)

            manage_positions(symbol)

        time.sleep(30)


if __name__ == "__main__":
    main()
