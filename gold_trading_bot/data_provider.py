import MetaTrader5 as mt5
import pandas as pd

TIMEFRAME_MAP = {
    "M5": mt5.TIMEFRAME_M5,
    "H1": mt5.TIMEFRAME_H1,
}


def ensure_symbol(symbol):
    info = mt5.symbol_info(symbol)

    if info is None:
        print(f"Symbol {symbol} not found")
        return False

    if not info.visible:
        mt5.symbol_select(symbol, True)

    return True


def get_rates(symbol, timeframe, bars=300):

    # Validate timeframe
    tf = TIMEFRAME_MAP.get(timeframe)
    if tf is None:
        raise ValueError(f"Invalid timeframe: {timeframe}")

    # Ensure symbol is available
    if not ensure_symbol(symbol):
        return None

    # Get market data
    rates = mt5.copy_rates_from_pos(symbol, tf, 0, bars)

    if rates is None or len(rates) == 0:
        print(f"No rates received for {symbol} {timeframe}")
        return None

    df = pd.DataFrame(rates)
    df["time"] = pd.to_datetime(df["time"], unit="s")

    return df

