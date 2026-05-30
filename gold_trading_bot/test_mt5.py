import MetaTrader5 as mt5

# Initialize connection
if mt5.initialize():
    print("MT5 CONNECTED SUCCESSFULLY")
    mt5.shutdown()
else:
    print("MT5 CONNECTION FAILED")
