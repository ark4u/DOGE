"""The raw archive, record sources and the Lok Sabha's Sitting days

Revision ID: 0001
Revises:
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0001"
down_revision = None


def upgrade() -> None:
    op.create_table(
        "raw_response",
        sa.Column("id", sa.BigInteger, sa.Identity(), primary_key=True),
        sa.Column("url", sa.Text, nullable=False),
        sa.Column("fetched_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("status", sa.Integer, nullable=False),
        sa.Column("body", sa.LargeBinary, nullable=False),
    )
    op.create_table(
        "record_source",
        sa.Column("record_type", sa.Text, primary_key=True),
        sa.Column("url", sa.Text, nullable=False),
        sa.Column("fetched_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_table(
        "sitting_day",
        sa.Column("lok_sabha", sa.SmallInteger, primary_key=True),
        sa.Column("date", sa.Date, primary_key=True),
        sa.Column("session", sa.SmallInteger, nullable=False),
    )


def downgrade() -> None:
    op.drop_table("sitting_day")
    op.drop_table("record_source")
    op.drop_table("raw_response")
