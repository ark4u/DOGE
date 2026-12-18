"""Persons, Members, Constituencies, Parties, daily Party snapshots and Member photos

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
        "party",
        sa.Column("id", sa.Integer, sa.Identity(), primary_key=True),
        sa.Column("name", sa.Text, nullable=False, unique=True),
        sa.Column("short_name", sa.Text, nullable=False),
    )
    op.create_table(
        "person",
        sa.Column("mpsno", sa.Integer, primary_key=True),
        sa.Column("name", sa.Text, nullable=False),
        sa.Column("lok_sabhas", sa.ARRAY(sa.SmallInteger), nullable=False),
        sa.Column("photo_url", sa.Text),
    )
    op.create_table(
        "constituency",
        sa.Column("id", sa.Integer, sa.Identity(), primary_key=True),
        sa.Column("state", sa.Text, nullable=False),
        sa.Column("name", sa.Text, nullable=False),
        sa.UniqueConstraint("state", "name"),
    )
    op.create_table(
        "member",
        sa.Column("id", sa.Integer, sa.Identity(), primary_key=True),
        sa.Column("lok_sabha", sa.SmallInteger, nullable=False),
        sa.Column("mpsno", sa.Integer, sa.ForeignKey("person.mpsno"), nullable=False),
        sa.Column("constituency_id", sa.Integer, sa.ForeignKey("constituency.id"), nullable=False),
        sa.Column("slug", sa.Text, nullable=False, unique=True),
        sa.Column("sitting", sa.Boolean, nullable=False),
        sa.Column("listed_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("lok_sabha", "mpsno", "constituency_id"),
    )
    op.create_table(
        "party_snapshot",
        sa.Column("member_id", sa.Integer, sa.ForeignKey("member.id"), primary_key=True),
        sa.Column("date", sa.Date, primary_key=True),
        sa.Column("party_id", sa.Integer, sa.ForeignKey("party.id"), nullable=False),
    )
    op.create_table(
        "photo",
        sa.Column("url", sa.Text, primary_key=True),
        sa.Column("media_type", sa.Text, nullable=False),
        sa.Column("content", sa.LargeBinary, nullable=False),
        sa.Column("fetched_at", sa.DateTime(timezone=True), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("photo")
    op.drop_table("party_snapshot")
    op.drop_table("member")
    op.drop_table("constituency")
    op.drop_table("person")
    op.drop_table("party")
