import pandas as pd
from sqlalchemy.orm import Session
from sqlalchemy import select
from models import Monster, init_db, SessionLocal

CSV_TO_MODEL = {
    "Name": "name",
    "Source": "source",
    "Page": "page",
    "Size": "size",
    "Type": "type",
    "Alignment": "alignment",
    "AC": "ac",
    "HP": "hp",
    "Speed": "speed",
    "Strength": "strength",
    "Dexterity": "dexterity",
    "Constitution": "constitution",
    "Intelligence": "intelligence",
    "Wisdom": "wisdom",
    "Charisma": "charisma",
    "Saving Throws": "saving_throws",
    "Skills": "skills",
    "Damage Vulnerabilities": "damage_vulnerabilities",
    "Damage Resistances": "damage_resistances",
    "Damage Immunities": "damage_immunities",
    "Condition Immunities": "condition_immunities",
    "Senses": "senses",
    "Languages": "languages",
    "CR": "cr",
    "Traits": "traits",
    "Actions": "actions",
    "Bonus Actions": "bonus_actions",
    "Reactions": "reactions",
    "Legendary Actions": "legendary_actions",
    "Mythic Actions": "mythic_actions",
    "Lair Actions": "lair_actions",
    "Regional Effects": "regional_effects",
    "Environment": "environment",
    "Treasure": "treasure",
}

def safe_int(x):
    try:
        return int(x)
    except Exception:
        try:
            return int(float(str(x)))
        except Exception:
            return None

def import_bestiary(csv_path: str):
    init_db()
    df = pd.read_csv(csv_path)
    df = df.fillna("")
    if set(['Name','Source','Page']).issubset(df.columns):
        df = df.drop_duplicates(subset=['Name','Source','Page'], keep='first')

    with SessionLocal() as session:
        for _, row in df.iterrows():
            exists = session.execute(
                select(Monster).where(
                    Monster.name == row.get('Name',''),
                    Monster.source == row.get('Source',''),
                    Monster.page == row.get('Page','')
                )
            ).scalars().first()
            if exists:
                continue

            data = {}
            extra = {}
            for col, val in row.items():
                if col in CSV_TO_MODEL:
                    data[CSV_TO_MODEL[col]] = val
                else:
                    extra[col] = val

            for ability in ["strength","dexterity","constitution","intelligence","wisdom","charisma"]:
                data[ability] = safe_int(data.get(ability, ""))

            m = Monster(**data, extra=extra or None)
            session.add(m)
        session.commit()
    print(f"✅ Imported {len(df)} monsters.")

if __name__ == "__main__":
    import sys
    if len(sys.argv) < 2:
        print("Usage: python import_csv.py /path/to/Bestiary.csv")
        raise SystemExit(1)
    import_bestiary(sys.argv[1])
