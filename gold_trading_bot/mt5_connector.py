import MetaTrader5 as mt5

MT5_CONNECTED = False
MT5_PATH = r"C:\Program Files\MetaTrader 5\terminal64.exe"


def connect(login=None, password=None, server=None):
    global MT5_CONNECTED

    if MT5_CONNECTED:
        return True

    if not mt5.initialize(
        path=MT5_PATH,
        login=login,
        password=password,
        server=server,
    ):
        print("MT5 initialization failed:", mt5.last_error())
        return False

    MT5_CONNECTED = True
    print("MT5 connected")
    return True


def shutdown():
    global MT5_CONNECTED
    if MT5_CONNECTED:
        mt5.shutdown()
        MT5_CONNECTED = False
        print("MT5 shutdown complete")


CRYPTO_SYMBOLS = ["BTCUSD", "ETHUSD"]  # Add more if needed

def market_is_open(symbol):
    tick = mt5.symbol_info_tick(symbol)
    if tick is None:
        return False
    if symbol in CRYPTO_SYMBOLS:
        return True  # Cryptos are always tradable
    # For forex/gold, check bid/ask
    return tick.bid > 0 and tick.ask > 0


def ensure_symbol(symbol):
    info = mt5.symbol_info(symbol)
    if info is None:
        print(f"Symbol {symbol} not found")
        return False

    if not info.visible:
        mt5.symbol_select(symbol, True)

    return True


def place_order(symbol, order_type, lot, sl, tp):
    if not ensure_symbol(symbol):
        return None

    tick = mt5.symbol_info_tick(symbol)
    if tick is None:
        print("No tick data")
        return None

    price = tick.ask if order_type == "BUY" else tick.bid

    request = {
        "action": mt5.TRADE_ACTION_DEAL,
        "symbol": symbol,
        "volume": lot,
        "type": mt5.ORDER_TYPE_BUY if order_type == "BUY" else mt5.ORDER_TYPE_SELL,
        "price": price,
        "sl": sl,
        "tp": tp,
        "deviation": 20,
        "magic": 123456,
        "comment": "Python MT5 bot",
        "type_time": mt5.ORDER_TIME_GTC,
        "type_filling": mt5.ORDER_FILLING_IOC,
    }

    result = mt5.order_send(request)
    return result
