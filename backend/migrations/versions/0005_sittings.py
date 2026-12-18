"""Sittings, from each Session's debate dates, and whether each Sitting day was held

Revision ID: 0005
Revises: 0004
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0005"
down_revision = "0004"


def upgrade() -> None:
    # Until the loader's sessions step runs again there are no Sittings, and every Sitting
    # day reads as scheduled.
    op.add_column("sitting_day", sa.Column("held", sa.Boolean))
    op.create_table(
        "sitting",
        sa.Column("lok_sabha", sa.SmallInteger, primary_key=True),
        sa.Column("date", sa.Date, primary_key=True),
        sa.Column("session", sa.SmallInteger, nullable=False),
    )


def downgrade() -> None:
    op.drop_table("sitting")
    op.drop_column("sitting_day", "held")
