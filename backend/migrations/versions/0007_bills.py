"""Bills, their official texts, and the back covers read for their Ministers in charge

Revision ID: 0007
Revises: 0006
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0007"
down_revision = "0006"


def upgrade() -> None:
    op.create_table(
        "bill",
        sa.Column("id", sa.Integer, sa.Identity(), primary_key=True),
        sa.Column("slug", sa.Text, nullable=False, unique=True),
        sa.Column("house", sa.Text, nullable=False),
        sa.Column("number", sa.Text, nullable=False),
        sa.Column("year", sa.SmallInteger, nullable=False),
        sa.Column("title", sa.Text, nullable=False),
        sa.Column("kind", sa.Text, nullable=False),
        sa.Column("category", sa.Text),
        sa.Column("ministry", sa.Text),
        sa.Column("ministry_id", sa.Integer, sa.ForeignKey("ministry.id")),
        sa.Column("in_charge", sa.Text),
        sa.Column("in_charge_person_id", sa.Integer, sa.ForeignKey("person.id")),
        sa.Column("introduced_date", sa.Date, nullable=False),
        sa.Column("passed_lok_sabha_date", sa.Date),
        sa.Column("passed_rajya_sabha_date", sa.Date),
        sa.Column("assented_date", sa.Date),
        sa.Column("act_number", sa.Text),
        sa.Column("act_year", sa.SmallInteger),
        sa.Column("status", sa.Text),
        sa.Column("fetched_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("house", "number", "year"),
        sa.CheckConstraint("house IN ('LS', 'RS')", name="bill_house"),
        sa.CheckConstraint("kind IN ('government', 'private_member')", name="bill_kind"),
    )
    op.create_table(
        "bill_document",
        sa.Column("bill_id", sa.Integer, sa.ForeignKey("bill.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("kind", sa.Text, primary_key=True),
        sa.Column("url", sa.Text, nullable=False),
    )
    op.create_table(
        "bill_text",
        sa.Column("url", sa.Text, primary_key=True),
        sa.Column("back_cover", sa.Text),
        sa.Column("fetched_at", sa.DateTime(timezone=True), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("bill_text")
    op.drop_table("bill_document")
    op.drop_table("bill")
