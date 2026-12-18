"""Attendance: each Member's code in the register for each Sitting; and Offices whose end
date is not published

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
    op.add_column(
        "office", sa.Column("end_not_published", sa.Boolean, nullable=False, server_default=sa.false())
    )
    op.create_check_constraint("office_end", "office", "NOT end_not_published OR last_date IS NULL")


def downgrade() -> None:
    op.drop_constraint("office_end", "office")
    op.drop_column("office", "end_not_published")
    op.drop_index("attendance_date", "attendance")
    op.drop_table("attendance")
