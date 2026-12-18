"""Questions: each Question answered in the Lok Sabha, and the Members who asked it

Revision ID: 0008
Revises: 0007
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import ARRAY

revision = "0008"
down_revision = "0007"


def upgrade() -> None:
    op.create_table(
        "question",
        sa.Column("id", sa.Integer, sa.Identity(), primary_key=True),
        sa.Column("lok_sabha", sa.SmallInteger, nullable=False),
        sa.Column("session", sa.SmallInteger, nullable=False),
        sa.Column("type", sa.Text, nullable=False),
        sa.Column("number", sa.Integer, nullable=False),
        sa.Column("slug", sa.Text, nullable=False, unique=True),
        sa.Column("answer_date", sa.Date, nullable=False),
        sa.Column("subject", sa.Text, nullable=False),
        sa.Column("ministry_id", sa.Integer, sa.ForeignKey("ministry.id")),
        sa.Column("ministry_as_given", sa.Text, nullable=False),
        sa.Column("askers_as_given", ARRAY(sa.Text), nullable=False),
        sa.Column("pdf_url", sa.Text),
        sa.Column("pdf_url_hindi", sa.Text),
        sa.Column("fetched_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("lok_sabha", "session", "type", "number"),
        sa.CheckConstraint("type IN ('STARRED', 'UNSTARRED')", name="question_type"),
    )
    op.create_index("question_answer_date", "question", ["answer_date"])
    op.create_index("question_ministry", "question", ["ministry_id"])
    op.create_table(
        "question_asker",
        sa.Column("question_id", sa.Integer, sa.ForeignKey("question.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("member_id", sa.Integer, sa.ForeignKey("member.id"), primary_key=True),
    )
    op.create_index("question_asker_member", "question_asker", ["member_id"])


def downgrade() -> None:
    op.drop_index("question_asker_member", "question_asker")
    op.drop_table("question_asker")
    op.drop_index("question_ministry", "question")
    op.drop_index("question_answer_date", "question")
    op.drop_table("question")
