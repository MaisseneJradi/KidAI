"""journal des décisions de la politique, feedbacks parent et sujet des messages (étape 8)

Revision ID: 0006
Revises: 0005
Create Date: 2026-12-08
"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

from alembic import op

revision: str = "0006"
down_revision: str | None = "0005"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

JSON_B = sa.JSON().with_variant(JSONB(), "postgresql")


def _message_fk() -> sa.Column:
    return sa.Column(
        "message_id",
        sa.String(32),
        sa.ForeignKey("messages.id", ondelete="CASCADE"),
        nullable=False,
    )


def upgrade() -> None:
    op.add_column(
        "messages",
        sa.Column("topic", sa.String(16), nullable=False, server_default="autre"),
    )
    op.create_table(
        "feedbacks",
        sa.Column("id", sa.String(32), primary_key=True),
        _message_fk(),
        sa.Column(
            "parent_id",
            sa.String(32),
            sa.ForeignKey("parents.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("rating", sa.String(8), nullable=False),
        sa.Column("comment", sa.Text(), nullable=True),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.UniqueConstraint("message_id", "parent_id"),
    )
    op.create_table(
        "decisions_log",
        sa.Column("id", sa.String(32), primary_key=True),
        _message_fk(),
        sa.Column("state_vector", JSON_B, nullable=False),
        sa.Column("action", sa.String(16), nullable=False),
        sa.Column("policy_version", sa.String(32), nullable=False),
        sa.Column("decided_by", sa.String(16), nullable=False),
        sa.Column("scores", JSON_B, nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
    )
    op.create_index("ix_decisions_log_message_id", "decisions_log", ["message_id"])


def downgrade() -> None:
    op.drop_index("ix_decisions_log_message_id", "decisions_log")
    op.drop_table("decisions_log")
    op.drop_table("feedbacks")
    op.drop_column("messages", "topic")
