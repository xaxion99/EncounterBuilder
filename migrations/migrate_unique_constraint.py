# Migration: replace Monster.name unique with composite unique(name, source, page)
import sqlite3
from pathlib import Path

DB = Path('../encounter_builder.db')
if not DB.exists():
    print('No database found. Nothing to migrate.')
    raise SystemExit(0)

conn = sqlite3.connect(DB.as_posix())
cur = conn.cursor()

cur.execute("PRAGMA table_info(monsters)")
cols = [r[1] for r in cur.fetchall()]
if 'name' not in cols:
    print('monsters table missing? aborting.')
    raise SystemExit(1)

print('Rebuilding monsters table...')
cur.execute('BEGIN')
cur.execute('ALTER TABLE monsters RENAME TO monsters_old')

cur.execute('''
CREATE TABLE monsters (
    id INTEGER PRIMARY KEY,
    name TEXT,
    source TEXT,
    page TEXT,
    size TEXT,
    type TEXT,
    alignment TEXT,
    ac TEXT,
    hp TEXT,
    speed TEXT,
    strength INTEGER,
    dexterity INTEGER,
    constitution INTEGER,
    intelligence INTEGER,
    wisdom INTEGER,
    charisma INTEGER,
    saving_throws TEXT,
    skills TEXT,
    damage_vulnerabilities TEXT,
    damage_resistances TEXT,
    damage_immunities TEXT,
    condition_immunities TEXT,
    senses TEXT,
    languages TEXT,
    cr TEXT,
    traits TEXT,
    actions TEXT,
    bonus_actions TEXT,
    reactions TEXT,
    legendary_actions TEXT,
    mythic_actions TEXT,
    lair_actions TEXT,
    regional_effects TEXT,
    environment TEXT,
    treasure TEXT,
    extra JSON,
    UNIQUE(name, source, page)
)
''')

cur.execute('''
INSERT INTO monsters
(name, source, page, size, type, alignment, ac, hp, speed, strength, dexterity, constitution, intelligence, wisdom, charisma, saving_throws, skills, damage_vulnerabilities, damage_resistances, damage_immunities, condition_immunities, senses, languages, cr, traits, actions, bonus_actions, reactions, legendary_actions, mythic_actions, lair_actions, regional_effects, environment, treasure, extra)
SELECT name, source, page, size, type, alignment, ac, hp, speed, strength, dexterity, constitution, intelligence, wisdom, charisma, saving_throws, skills, damage_vulnerabilities, damage_resistances, damage_immunities, condition_immunities, senses, languages, cr, traits, actions, bonus_actions, reactions, legendary_actions, mythic_actions, lair_actions, regional_effects, environment, treasure, extra
FROM monsters_old
GROUP BY name, source, page
''')

cur.execute('DROP TABLE monsters_old')
conn.commit()
conn.close()
print('✅ Migration complete.')
