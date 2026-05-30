def trading_allowed():
    try:
        with open("trading_enabled.txt", "r") as f:
            return f.read().strip() == "ON"
    except:
        return False

def set_trading_enabled(enabled):
    with open("trading_enabled.txt", "w") as f:
        f.write("ON" if enabled else "OFF")