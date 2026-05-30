from datetime import datetime

HIGH_IMPACT_HOURS = [12, 13, 14]  # GMT news window

def news_block():
    hour = datetime.utcnow().hour
    return hour in HIGH_IMPACT_HOURS
