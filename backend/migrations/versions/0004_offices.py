"""Offices and Ministries, and Persons who are not Members of the Lok Sabha

A Minister who sits in the Rajya Sabha is a Person with no Lok Sabha number, so a
Person is now numbered by an id of our own, with sansad.in's Lok Sabha number
(mpsno) or Rajya Sabha number (rs_mpsno), or both.

Revision ID: 0004
Revises: 0003
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0004"
down_revision = "0003"


def upgrade() -> None:
    op.drop_constraint("member_mpsno_fkey", "member", type_="foreignkey")
    op.drop_constraint("person_pkey", "person", type_="primary")
    op.add_column("person", sa.Column("id", sa.Integer, sa.Identity(), nullable=False))
    op.create_primary_key("person_pkey", "person", ["id"])
    # As a primary key, mpsno was created SERIAL: drop its counter, or a Person with no
    # Lok Sabha number would be given one.
    op.alter_column("person", "mpsno", nullable=True, server_default=None)
    op.execute("DROP SEQUENCE person_mpsno_seq")
    op.create_unique_constraint("person_mpsno_key", "person", ["mpsno"])
    op.add_column("person", sa.Column("rs_mpsno", sa.Integer, unique=True))
    op.create_check_constraint("person_numbered", "person", "mpsno IS NOT NULL OR rs_mpsno IS NOT NULL")
    op.alter_column("person", "lok_sabhas", nullable=True)
    op.create_foreign_key("member_mpsno_fkey", "member", "person", ["mpsno"], ["mpsno"])

    op.create_table(
        "ministry",
        sa.Column("id", sa.Integer, sa.Identity(), primary_key=True),
        sa.Column("slug", sa.Text, nullable=False, unique=True),
        sa.Column("name", sa.Text, nullable=False),
    )
    op.create_table(
        "office",
        sa.Column("id", sa.Integer, sa.Identity(), primary_key=True),
        sa.Column("person_id", sa.Integer, sa.ForeignKey("person.id"), nullable=False),
        sa.Column("kind", sa.Text, nullable=False),
        sa.Column("level", sa.Text),
        sa.Column("first_date", sa.Date, nullable=False),
        sa.Column("last_date", sa.Date),
        sa.Column("source_url", sa.Text, nullable=False),
        sa.Column("fetched_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "kind IN ('minister', 'speaker', 'deputy_speaker', 'leader_of_the_opposition')", name="office_kind"
        ),
        sa.CheckConstraint("(kind = 'minister') = (level IS NOT NULL)", name="office_level"),
        sa.CheckConstraint("last_date IS NULL OR last_date >= first_date", name="office_dates"),
    )
    op.create_table(
        "office_ministry",
        sa.Column("office_id", sa.Integer, sa.ForeignKey("office.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("ministry_id", sa.Integer, sa.ForeignKey("ministry.id"), primary_key=True),
    )


def downgrade() -> None:
    op.drop_table("office_ministry")
    op.drop_table("office")
    op.drop_table("ministry")
    op.execute("DELETE FROM person WHERE mpsno IS NULL")
    op.drop_constraint("member_mpsno_fkey", "member", type_="foreignkey")
    op.alter_column("person", "lok_sabhas", nullable=False)
    op.drop_constraint("person_numbered", "person", type_="check")
    op.drop_column("person", "rs_mpsno")
    op.drop_constraint("person_mpsno_key", "person", type_="unique")
    op.drop_constraint("person_pkey", "person", type_="primary")
    op.drop_column("person", "id")
    # The counter is not put back: a Lok Sabha number is always sansad.in's.
    op.alter_column("person", "mpsno", nullable=False)
    op.create_primary_key("person_pkey", "person", ["mpsno"])
    op.create_foreign_key("member_mpsno_fkey", "member", "person", ["mpsno"], ["mpsno"])
