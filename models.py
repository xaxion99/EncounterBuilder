from sqlalchemy import (
    create_engine, Column, Integer, String, Float, Text, ForeignKey, JSON, UniqueConstraint
)
from sqlalchemy.orm import declarative_base, relationship, sessionmaker

DATABASE_URL = "sqlite:///encounter_builder.db"

engine = create_engine(DATABASE_URL, echo=False, future=True)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)
Base = declarative_base()

class Monster(Base):
    __tablename__ = "monsters"
    __table_args__ = (
        UniqueConstraint('name','source','page', name='uq_monster_name_source_page'),
    )

    id = Column(Integer, primary_key=True)
    name = Column(String, index=True)
    source = Column(String)
    page = Column(String)
    size = Column(String)
    type = Column(String)
    alignment = Column(String)
    ac = Column(String)
    hp = Column(String)
    speed = Column(String)
    strength = Column(Integer)
    dexterity = Column(Integer)
    constitution = Column(Integer)
    intelligence = Column(Integer)
    wisdom = Column(Integer)
    charisma = Column(Integer)
    saving_throws = Column(String)
    skills = Column(String)
    damage_vulnerabilities = Column(String)
    damage_resistances = Column(String)
    damage_immunities = Column(String)
    condition_immunities = Column(String)
    senses = Column(String)
    languages = Column(String)
    cr = Column(String)
    traits = Column(Text)
    actions = Column(Text)
    bonus_actions = Column(Text)
    reactions = Column(Text)
    legendary_actions = Column(Text)
    mythic_actions = Column(Text)
    lair_actions = Column(Text)
    regional_effects = Column(Text)
    environment = Column(String)
    treasure = Column(Text)
    extra = Column(JSON, nullable=True)

class Group(Base):
    __tablename__ = "groups"
    id = Column(Integer, primary_key=True)
    name = Column(String, unique=True, index=True)
    notes = Column(Text, nullable=True)

    members = relationship("GroupMonster", back_populates="group", cascade="all, delete-orphan")

class GroupMonster(Base):
    __tablename__ = "group_monsters"
    id = Column(Integer, primary_key=True)
    group_id = Column(Integer, ForeignKey("groups.id", ondelete="CASCADE"))
    monster_id = Column(Integer, ForeignKey("monsters.id"))
    quantity = Column(Integer, default=1)

    group = relationship("Group", back_populates="members")
    monster = relationship("Monster")

class Encounter(Base):
    __tablename__ = "encounters"
    id = Column(Integer, primary_key=True)
    name = Column(String, unique=True, index=True)
    party_level = Column(Integer, default=1)
    party_size = Column(Integer, default=4)
    notes = Column(Text, nullable=True)
    party_json = Column(JSON, nullable=True)

    entries = relationship("EncounterEntry", back_populates="encounter", cascade="all, delete-orphan")

class EncounterEntry(Base):
    __tablename__ = "encounter_entries"
    id = Column(Integer, primary_key=True)
    encounter_id = Column(Integer, ForeignKey("encounters.id", ondelete="CASCADE"))
    monster_id = Column(Integer, ForeignKey("monsters.id"), nullable=True)
    group_id = Column(Integer, ForeignKey("groups.id"), nullable=True)
    quantity = Column(Integer, default=1)
    notes = Column(Text, nullable=True)
    hp = Column(Integer, nullable=True)
    initiative = Column(Integer, nullable=True)

    encounter = relationship("Encounter", back_populates="entries")
    monster = relationship("Monster")
    group = relationship("Group")

def init_db():
    Base.metadata.create_all(bind=engine)

if __name__ == "__main__":
    init_db()
    print("✅ Database initialized.")
