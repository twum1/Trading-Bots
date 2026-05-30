import json
import os
import logging

AI_MEMORY_FILE = "ai_memory.json"
BASE_THRESHOLD = 0.55   # lowered from 0.65
LEARNING_BOOST = 0.05
MAX_CONFIDENCE = 0.90

# ==========================
# LOAD MEMORY
# ==========================
def load_memory():
    if not os.path.exists(AI_MEMORY_FILE):
        return {}
    with open(AI_MEMORY_FILE, "r") as f:
        return json.load(f)

def save_memory(memory):
    with open(AI_MEMORY_FILE, "w") as f:
        json.dump(memory, f)

# ==========================
# SCORE ENGINE
# ==========================
def ai_score_setup(symbol, direction, bos, choch, news_active):
    memory = load_memory()
    key = f"{symbol}_{direction}"

    win_rate = memory.get(key, {}).get("win_rate", 0.5)

    score = 0.5  # base neutral

    # Market structure
    if bos:
        score += 0.15
    if choch:
        score -= 0.15

    # News penalty
    if news_active:
        score -= 0.05

    # Learned win-rate weight
    score += (win_rate - 0.5)

    # Clamp score
    score = max(0.0, min(score, MAX_CONFIDENCE))

    logging.info(f"AI SCORE BREAKDOWN | Base=0.5 | WinRate={win_rate} | Final={score}")

    return score

# ==========================
# LEARNING FUNCTION
# ==========================
def update_ai_memory(symbol, direction, profit):
    memory = load_memory()
    key = f"{symbol}_{direction}"

    if key not in memory:
        memory[key] = {"wins": 0, "losses": 0}

    if profit > 0:
        memory[key]["wins"] += 1
    else:
        memory[key]["losses"] += 1

    wins = memory[key]["wins"]
    losses = memory[key]["losses"]
    total = wins + losses

    win_rate = wins / total if total > 0 else 0.5
    memory[key]["win_rate"] = win_rate

    save_memory(memory)

    logging.info(f"AI MEMORY UPDATED | {symbol} {direction} | WR={win_rate}")
