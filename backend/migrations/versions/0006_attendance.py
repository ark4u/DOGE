"""Attendance: each Member's code in the register for each Sitting; the day a Member's
seat fell vacant, as their position history publishes it; and Offices whose end date is
not published

Revision ID: 0006
Revises: 0005
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0006"
down_revision = "0005"


def upgrade() -> None:
    op.create_table(
        "attendance",
        sa.Column("member_id", sa.Integer, sa.ForeignKey("member.id"), primary_key=True),
        sa.Column("date", sa.Date, primary_key=True),
        sa.Column("code", sa.Text, nullable=False),
        sa.CheckConstraint("code IN ('S', 'S*', 'S#', 'NS', 'NS@', 'NR')", name="attendance_code"),
    )
    op.create_index("attendance_date", "attendance", ["date"])
    op.add_column("member", sa.Column("vacated_on", sa.Date))
    op.add_column("member", sa.Column("vacated_fetched_at", sa.DateTime(timezone=True)))
    op.create_check_constraint("member_vacated", "member", "(vacated_on IS NULL) = (vacated_fetched_at IS NULL)")
    op.add_column(
        "office", sa.Column("end_not_published", sa.Boolean, nullable=False, server_default=sa.false())
    )
    op.create_check_constraint("office_end", "office", "NOT end_not_published OR last_date IS NULL")


def downgrade() -> None:
    op.drop_constraint("office_end", "office")
    op.drop_column("office", "end_not_published")
    op.drop_constraint("member_vacated", "member")
    op.drop_column("member", "vacated_fetched_at")
    op.drop_column("member", "vacated_on")
    op.drop_index("attendance_date", "attendance")
    op.drop_table("attendance")
