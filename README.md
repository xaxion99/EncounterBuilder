# DnD 5e Encounter Builder (Qt)

Local, free, and offline encounter builder.

## Features
- Full Monster Editor (create/edit/delete)
- Groups (bundles)
- Encounter builder with DMG math (XP, adjusted XP, difficulty)
- Filters: Search, CR Min/Max, Type, Source, Environment
- Bulk add selected monsters with quantity
- Mixed-level party difficulty (Party dock → Edit Party Levels…)
- Inline editing in the encounter table: Qty, Initiative, HP, Notes
- Import/Export Encounter JSON
- Export/Import FULL DB (JSON)
- Export Encounter to PDF
- Dockable UI + keyboard shortcuts

## Install
```bash
python -m venv .venv
# Windows:
.venv\Scripts\activate
# macOS/Linux:
source .venv/bin/activate

pip install -r requirements.txt
```

## First Run
```bash
python import_csv.py /full/path/to/Bestiary.csv
python app_qt.py
```

## Migration scripts (if upgrading from older versions)
```bash
python migrate_unique_constraint.py
python migrate_encounter_v2.py
```
