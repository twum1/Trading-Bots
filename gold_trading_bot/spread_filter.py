# spread_filter.py
import MetaTrader5 as mt5

def spread_ok(symbol, max_spread):
    tick = mt5.symbol_info_tick(symbol)
    if tick is None:
        return False

    spread = tick.ask - tick.bid
    return spread <= max_spread

