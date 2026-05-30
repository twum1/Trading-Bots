import MetaTrader5 as mt5
import pandas as pd

# =============================
# DATA FETCH
# =============================
def get_rates(symbol, timeframe, bars=200):
    tf_map = {
        "M5": mt5.TIMEFRAME_M5,
        "M15": mt5.TIMEFRAME_M15,
        "M30": mt5.TIMEFRAME_M30,
        "H1": mt5.TIMEFRAME_H1,
    }

    rates = mt5.copy_rates_from_pos(symbol, tf_map[timeframe], 0, bars)
    if rates is None:
        return None

    df = pd.DataFrame(rates)
    df["time"] = pd.to_datetime(df["time"], unit="s")
    return df

# =============================
# INDICATORS
# =============================
def ema(series, period):
    return series.ewm(span=period, adjust=False).mean()

def atr(df, period=14):
    high_low = df['high'] - df['low']
    high_close = (df['high'] - df['close'].shift()).abs()
    low_close = (df['low'] - df['close'].shift()).abs()
    ranges = pd.concat([high_low, high_close, low_close], axis=1)
    true_range = ranges.max(axis=1)
    return true_range.rolling(period).mean()

# =============================
# TREND DIRECTION
# =============================
def trend_direction(df):
    if df is None or len(df) < 50:
        return None

    df["ema21"] = ema(df["close"], 21)
    df["ema50"] = ema(df["close"], 50)

    if df["ema21"].iloc[-1] > df["ema50"].iloc[-1]:
        return "BUY"
    elif df["ema21"].iloc[-1] < df["ema50"].iloc[-1]:
        return "SELL"
    return None

# =============================
# ENTRY SIGNAL (M5 SCALPING)
# =============================
def entry_signal(df, trend):
    if df is None or len(df) < 30:
        return None

    df["ema9"] = ema(df["close"], 9)
    df["ema21"] = ema(df["close"], 21)

    last = df.iloc[-1]
    prev = df.iloc[-2]

    # BUY SCALP
    if (
        trend == "BUY"
        and prev["close"] < prev["ema9"]
        and last["close"] > last["ema9"]
        and last["ema9"] > last["ema21"]
    ):
        return "BUY"

    # SELL SCALP
    if (
        trend == "SELL"
        and prev["close"] > prev["ema9"]
        and last["close"] < last["ema9"]
        and last["ema9"] < last["ema21"]
    ):
        return "SELL"

    return None

# =============================
# ALEXG MARKET STRUCTURE (IMPROVED)
# =============================
def alexg_market_structure(df, lookback=20):
    """
    Returns: (trend, BOS, CHoCH)
    """

    if df is None or len(df) < lookback:
        return None, False, False

    recent = df.tail(lookback)

    highs = recent["high"]
    lows = recent["low"]

    trend = None
    bos = False
    choch = False

    # === Determine Trend Using Swing Logic ===
    higher_highs = highs.iloc[-1] > highs.max()
    lower_lows = lows.iloc[-1] < lows.min()

    if highs.iloc[-1] > highs.iloc[-5] and lows.iloc[-1] > lows.iloc[-5]:
        trend = "BUY"
    elif highs.iloc[-1] < highs.iloc[-5] and lows.iloc[-1] < lows.iloc[-5]:
        trend = "SELL"

    # === Break of Structure (BOS) ===
    prev_high = highs.iloc[:-1].max()
    prev_low = lows.iloc[:-1].min()

    if trend == "BUY" and highs.iloc[-1] > prev_high:
        bos = True

    if trend == "SELL" and lows.iloc[-1] < prev_low:
        bos = True

    # === Change of Character (CHoCH) ===
    if trend == "BUY" and lows.iloc[-1] < prev_low:
        choch = True

    if trend == "SELL" and highs.iloc[-1] > prev_high:
        choch = True

    return trend, bos, choch

