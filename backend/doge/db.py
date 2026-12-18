"""The database schema. Migrations in migrations/versions/ create it; this module is
how the loader and the read API name its tables."""

from __future__ import annotations

from sqlalchemy import (
    BigInteger,
    Column,
    Date,
    DateTime,
    Engine,
    Identity,
    Integer,
    LargeBinary,
    MetaData,
    SmallInteger,
    Table,
    Text,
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

# A date on which the Lok Sabha is scheduled to sit, according to its official calendar.
sitting_day = Table(
    "sitting_day",
    metadata,
    Column("lok_sabha", SmallInteger, primary_key=True),
    Column("date", Date, primary_key=True),
    Column("session", SmallInteger, nullable=False),
)


def make_engine(database_url: str) -> Engine:
    return create_engine(database_url, pool_pre_ping=True)
