"""Day papers: each Sitting day's official papers and hourly uncorrected debates, as
links with the time each was first seen; and the address of the Lok Sabha's live video

Revision ID: 0008
Revises: 0007
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0008"
down_revision = "0007"


def upgrade() -> None:
    op.create_table(
        "day_paper",
        sa.Column("date", sa.Date, primary_key=True),
        sa.Column("kind", sa.Text, primary_key=True),
        sa.Column("part", sa.Text, primary_key=True, server_default=""),
        sa.Column("url", sa.Text, nullable=False),
        sa.Column("first_seen_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("replaced_at", sa.DateTime(timezone=True)),
        sa.Column("found_late", sa.Boolean, nullable=False, server_default=sa.false()),
        sa.CheckConstraint(
            "kind IN ('list_of_business', 'revised_list_of_business', 'supplementary_list_of_business', "
            "'bulletin_1', 'bulletin_2', 'uncorrected_debate')",
            name="day_paper_kind",
        ),
    )
    op.create_table(
        "live_video",
        sa.Column("house", sa.Text, primary_key=True),
        sa.Column("url", sa.Text, nullable=False),
    )


def downgrade() -> None:
    op.drop_table("live_video")
    op.drop_table("day_paper")
