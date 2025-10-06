# DMG encounter math helpers for 5e

CR_XP = {
    "0": 10, "1/8": 25, "1/4": 50, "1/2": 100,
    "1": 200, "2": 450, "3": 700, "4": 1100,
    "5": 1800, "6": 2300, "7": 2900, "8": 3900,
    "9": 5000, "10": 5900, "11": 7200, "12": 8400,
    "13": 10000, "14": 11500, "15": 13000, "16": 15000,
    "17": 18000, "18": 20000, "19": 22000, "20": 25000,
    "21": 33000, "22": 41000, "23": 50000, "24": 62000,
    "25": 75000, "26": 90000, "27": 105000, "28": 120000,
    "29": 135000, "30": 155000
}

# XP thresholds per character by level (DMG p.82)
THRESHOLDS = {
    1: {"easy": 25, "medium": 50, "hard": 75, "deadly": 100},
    2: {"easy": 50, "medium": 100, "hard": 150, "deadly": 200},
    3: {"easy": 75, "medium": 150, "hard": 225, "deadly": 400},
    4: {"easy": 125, "medium": 250, "hard": 375, "deadly": 500},
    5: {"easy": 250, "medium": 500, "hard": 750, "deadly": 1100},
    6: {"easy": 300, "medium": 600, "hard": 900, "deadly": 1400},
    7: {"easy": 350, "medium": 750, "hard": 1100, "deadly": 1700},
    8: {"easy": 450, "medium": 900, "hard": 1400, "deadly": 2100},
    9: {"easy": 550, "medium": 1100, "hard": 1600, "deadly": 2400},
    10: {"easy": 600, "medium": 1200, "hard": 1900, "deadly": 2800},
    11: {"easy": 800, "medium": 1600, "hard": 2400, "deadly": 3600},
    12: {"easy": 1000, "medium": 2000, "hard": 3000, "deadly": 4500},
    13: {"easy": 1100, "medium": 2200, "hard": 3400, "deadly": 5100},
    14: {"easy": 1250, "medium": 2500, "hard": 3800, "deadly": 5700},
    15: {"easy": 1400, "medium": 2800, "hard": 4300, "deadly": 6400},
    16: {"easy": 1600, "medium": 3200, "hard": 4800, "deadly": 7200},
    17: {"easy": 2000, "medium": 3900, "hard": 5900, "deadly": 8800},
    18: {"easy": 2100, "medium": 4200, "hard": 6300, "deadly": 9500},
    19: {"easy": 2400, "medium": 4900, "hard": 7300, "deadly": 10900},
    20: {"easy": 2800, "medium": 5700, "hard": 8500, "deadly": 12700},
}

def monster_multiplier(num_monsters: int, party_size: int) -> float:
    if num_monsters <= 1:
        base = 1.0
    elif num_monsters == 2:
        base = 1.5
    elif 3 <= num_monsters <= 6:
        base = 2.0
    elif 7 <= num_monsters <= 10:
        base = 2.5
    elif 11 <= num_monsters <= 14:
        base = 3.0
    else:
        base = 4.0

    if party_size <= 2:
        base *= 1.5
    elif party_size >= 6:
        base *= 0.5
    return base

def party_thresholds(party_level: int, party_size: int) -> dict:
    level = max(1, min(20, int(party_level)))
    per_char = THRESHOLDS[level]
    return {k: v * party_size for k, v in per_char.items()}

def difficulty_from_xp(adjusted_xp: int, party_level: int, party_size: int) -> str:
    th = party_thresholds(party_level, party_size)
    if adjusted_xp < th["easy"]:
        return "Trivial"
    elif adjusted_xp < th["medium"]:
        return "Easy"
    elif adjusted_xp < th["hard"]:
        return "Medium"
    elif adjusted_xp < th["deadly"]:
        return "Hard"
    else:
        return "Deadly"
