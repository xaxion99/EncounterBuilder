from sqlalchemy.orm import Session
from sqlalchemy import select
from models import SessionLocal, Monster, Group, GroupMonster, Encounter, EncounterEntry

def export_db(json_path: str):
    with SessionLocal() as session:
        data = {
            "monsters": [],
            "groups": [],
            "encounters": [],
        }

        for m in session.execute(select(Monster)).scalars():
            data["monsters"].append({
                "id": m.id,
                "name": m.name,
                "source": m.source,
                "page": m.page,
                "size": m.size,
                "type": m.type,
                "alignment": m.alignment,
                "ac": m.ac,
                "hp": m.hp,
                "speed": m.speed,
                "strength": m.strength,
                "dexterity": m.dexterity,
                "constitution": m.constitution,
                "intelligence": m.intelligence,
                "wisdom": m.wisdom,
                "charisma": m.charisma,
                "saving_throws": m.saving_throws,
                "skills": m.skills,
                "damage_vulnerabilities": m.damage_vulnerabilities,
                "damage_resistances": m.damage_resistances,
                "damage_immunities": m.damage_immunities,
                "condition_immunities": m.condition_immunities,
                "senses": m.senses,
                "languages": m.languages,
                "cr": m.cr,
                "traits": m.traits,
                "actions": m.actions,
                "bonus_actions": m.bonus_actions,
                "reactions": m.reactions,
                "legendary_actions": m.legendary_actions,
                "mythic_actions": m.mythic_actions,
                "lair_actions": m.lair_actions,
                "regional_effects": m.regional_effects,
                "environment": m.environment,
                "treasure": m.treasure,
                "extra": m.extra,
            })

        for g in session.execute(select(Group)).scalars():
            data["groups"].append({
                "id": g.id,
                "name": g.name,
                "notes": g.notes,
                "members": [{"monster_id": gm.monster_id, "quantity": gm.quantity} for gm in g.members],
            })

        for e in session.execute(select(Encounter)).scalars():
            data["encounters"].append({
                "id": e.id,
                "name": e.name,
                "party_level": e.party_level,
                "party_size": e.party_size,
                "notes": e.notes,
                "party_json": e.party_json,
                "entries": [
                    {
                        "monster_id": ee.monster_id,
                        "group_id": ee.group_id,
                        "quantity": ee.quantity,
                        "initiative": ee.initiative,
                        "hp": ee.hp,
                        "notes": ee.notes
                    } for ee in e.entries
                ]
            })

    import json
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

def import_db(json_path: str, merge: bool = True):
    import json
    from sqlalchemy import select
    with open(json_path, "r", encoding="utf-8") as f:
        data = json.load(f)

    with SessionLocal() as session:
        existing = {}
        for m in session.execute(select(Monster)).scalars():
            existing[(m.name or '', m.source or '', m.page or '')] = m

        for md in data.get("monsters", []):
            key = (md.get("name",""), md.get("source",""), md.get("page",""))
            m = existing.get(key)
            if not m:
                m = Monster(**{k: md.get(k) for k in md.keys() if k in Monster.__table__.c})
                session.add(m)
            else:
                if merge:
                    for field in md:
                        if field in Monster.__table__.c and md[field] is not None:
                            setattr(m, field, md[field])
        session.commit()

        from models import Group, GroupMonster
        gname_to_group = { g.name: g for g in session.execute(select(Group)).scalars() }
        for gd in data.get("groups", []):
            g = gname_to_group.get(gd.get("name"))
            if not g:
                g = Group(name=gd.get("name"), notes=gd.get("notes"))
                session.add(g)
                session.commit()
                gname_to_group[g.name] = g
            else:
                if merge and gd.get("notes"):
                    g.notes = gd["notes"]
            for gm in list(g.members):
                session.delete(gm)
            for entry in gd.get("members", []):
                mid = entry.get("monster_id")
                qty = entry.get("quantity", 1)
                if mid is None:
                    continue
                session.add(GroupMonster(group_id=g.id, monster_id=mid, quantity=qty))
            session.commit()

        from models import Encounter, EncounterEntry
        ename_to_enc = { e.name: e for e in session.execute(select(Encounter)).scalars() }
        for ed in data.get("encounters", []):
            e = ename_to_enc.get(ed.get("name"))
            if not e:
                e = Encounter(name=ed.get("name"), party_level=ed.get("party_level", 1), party_size=ed.get("party_size", 4), notes=ed.get("notes"), party_json=ed.get("party_json"))
                session.add(e)
                session.commit()
                ename_to_enc[e.name] = e
            else:
                if merge:
                    e.party_level = ed.get("party_level", e.party_level)
                    e.party_size  = ed.get("party_size", e.party_size)
                    e.notes       = ed.get("notes", e.notes)
                    e.party_json  = ed.get("party_json", e.party_json)
            for ee in list(e.entries):
                session.delete(ee)
            session.commit()
            for ent in ed.get("entries", []):
                session.add(EncounterEntry(encounter_id=e.id,
                                           monster_id=ent.get("monster_id"),
                                           group_id=ent.get("group_id"),
                                           quantity=ent.get("quantity",1),
                                           initiative=ent.get("initiative"),
                                           hp=ent.get("hp"),
                                           notes=ent.get("notes")))
            session.commit()
