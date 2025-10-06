# Migration: add EncounterEntry.notes/hp/initiative and Encounter.party_json
import sqlite3

DB = 'encounter_builder.db'
conn = sqlite3.connect(DB)
cur = conn.cursor()

def add_col(table, col, coltype):
    cur.execute(f"PRAGMA table_info({table})")
    cols = [r[1] for r in cur.fetchall()]
    if col not in cols:
        cur.execute(f"ALTER TABLE {table} ADD COLUMN {col} {coltype}")
        print(f"Added {table}.{col}")
    else:
        print(f"{table}.{col} already exists")

add_col('encounters', 'party_json', 'JSON')
add_col('encounter_entries', 'notes', 'TEXT')
add_col('encounter_entries', 'hp', 'INTEGER')
add_col('encounter_entries', 'initiative', 'INTEGER')

conn.commit()
conn.close()
print('✅ Migration complete.')
