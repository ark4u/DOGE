"""The database schema. Migrations in migrations/versions/ create it; this module is
how the loader and the read API name its tables."""

from __future__ import annotations

from sqlalchemy import (
    ARRAY,
    BigInteger,
    Boolean,
    Column,
    Date,
    DateTime,
    Engine,
    ForeignKey,
    Identity,
    Integer,
    LargeBinary,
    MetaData,
    SmallInteger,
    Table,
    Text,
    UniqueConstraint,
    create_engine,
)

metadata = MetaData()

# Every sansad.in response, as it came: the debugging record and the source of
# test fixtures (ADR 0003). Append-only.
raw_response = Table(
    "raw_response",
    metadata,
    Column("id", BigInteger, Identity(), primary_key=True),
    Column("url", Text, nullable=False),
    Column("fetched_at", DateTime(timezone=True), nullable=False),
    Column("status", Integer, nullable=False),
    Column("body", LargeBinary, nullable=False),
)

# Where each record type was last loaded from, and when: its "data up to" date.
# One row per record type, named by the constants below the table.
record_source = Table(
    "record_source",
    metadata,
    Column("record_type", Text, primary_key=True),
    Column("url", Text, nullable=False),
    Column("fetched_at", DateTime(timezone=True), nullable=False),
)

SITTING_DAYS = "sitting_day"
MEMBERS = "member"
VACANT_CONSTITUENCIES = "vacant_constituency"

# A date on which the Lok Sabha is scheduled to sit, according to its official calendar.
# Its Sitting period is the one in sitting_period whose dates include it.
sitting_day = Table(
    "sitting_day",
    metadata,
    Column("lok_sabha", SmallInteger, primary_key=True),
    Column("date", Date, primary_key=True),
    Column("session", SmallInteger, nullable=False),
)

# One continuous stretch of a Session's Sittings. Its dates are the first and last
# Sitting days in it, which can differ from the period the source states.
sitting_period = Table(
    "sitting_period",
    metadata,
    Column("lok_sabha", SmallInteger, primary_key=True),
    Column("session", SmallInteger, primary_key=True),
    Column("number", SmallInteger, primary_key=True),
    Column("first_date", Date, nullable=False),
    Column("last_date", Date, nullable=False),
)


# A Party, or Independent, as sansad.in names it.
party = Table(
    "party",
    metadata,
    Column("id", Integer, Identity(), primary_key=True),
    Column("name", Text, nullable=False, unique=True),
    Column("short_name", Text, nullable=False),
)

# A human being who takes part in the Lok Sabha, numbered as sansad.in numbers them
# (mpsno), the same in every Lok Sabha. Nothing personal is kept (ADR 0004).
person = Table(
    "person",
    metadata,
    Column("mpsno", Integer, primary_key=True),
    Column("name", Text, nullable=False),
    Column("lok_sabhas", ARRAY(SmallInteger), nullable=False),
    # Where sansad.in publishes the official photo; our own copy is in `photo`.
    Column("photo_url", Text),
)

constituency = Table(
    "constituency",
    metadata,
    Column("id", Integer, Identity(), primary_key=True),
    Column("state", Text, nullable=False),
    Column("name", Text, nullable=False),
    UniqueConstraint("state", "name"),
)

# One Person holding one Constituency in a Lok Sabha. `sitting` says whether the
# Member was in sansad.in's list of sitting Members at the last load, and
# `listed_at` when that list last named them: the time their facts are from.
member = Table(
    "member",
    metadata,
    Column("id", Integer, Identity(), primary_key=True),
    Column("lok_sabha", SmallInteger, nullable=False),
    Column("mpsno", Integer, ForeignKey("person.mpsno"), nullable=False),
    Column("constituency_id", Integer, ForeignKey("constituency.id"), nullable=False),
    Column("slug", Text, nullable=False, unique=True),
    Column("sitting", Boolean, nullable=False),
    Column("listed_at", DateTime(timezone=True), nullable=False),
    UniqueConstraint("lok_sabha", "mpsno", "constituency_id"),
)

# A Member's Party on the date of a load: Party history is built from these (ADR 0003).
party_snapshot = Table(
    "party_snapshot",
    metadata,
    Column("member_id", Integer, ForeignKey("member.id"), primary_key=True),
    Column("date", Date, primary_key=True),
    Column("party_id", Integer, ForeignKey("party.id"), nullable=False),
)

# Our own copies of official Member photos, by the address they came from (ADR 0004).
photo = Table(
    "photo",
    metadata,
    Column("url", Text, primary_key=True),
    Column("media_type", Text, nullable=False),
    Column("content", LargeBinary, nullable=False),
    Column("fetched_at", DateTime(timezone=True), nullable=False),
)


def make_engine(database_url: str) -> Engine:
    return create_engine(database_url, pool_pre_ping=True)
