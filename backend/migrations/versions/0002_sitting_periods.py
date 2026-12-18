"""Sitting periods of each Session

Revision ID: 0002
Revises: 0001
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0002"
down_revision = "0001"


def upgrade() -> None:
    op.create_table(
        "sitting_period",
        sa.Column("lok_sabha", sa.SmallInteger, primary_key=True),
        sa.Column("session", sa.SmallInteger, primary_key=True),
        sa.Column("number", sa.SmallInteger, primary_key=True),
        sa.Column("first_date", sa.Date, nullable=False),
        sa.Column("last_date", sa.Date, nullable=False),
    )


def downgrade() -> None:
    op.drop_table("sitting_period")
