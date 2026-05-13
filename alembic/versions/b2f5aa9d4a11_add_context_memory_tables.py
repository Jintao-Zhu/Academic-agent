"""add_context_memory_tables

Revision ID: b2f5aa9d4a11
Revises: 7e3f41e82d11, aaa81173dce5
Create Date: 2026-04-25 00:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "b2f5aa9d4a11"
down_revision: Union[str, Sequence[str], None] = ("7e3f41e82d11", "aaa81173dce5")
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        "session_states",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("session_id", sa.String(), nullable=False),
        sa.Column("project_id", sa.Integer(), nullable=False),
        sa.Column("current_task_type", sa.Enum("summary", "compare", "gap_analysis", "qa", "graph_build", "report", name="sessiontasktype", native_enum=False), nullable=False),
        sa.Column("active_paper_ids", sa.Text(), nullable=True),
        sa.Column("active_entities", sa.Text(), nullable=True),
        sa.Column("output_mode", sa.String(), nullable=True),
        sa.Column("language", sa.String(), nullable=True),
        sa.Column("constraints_json", sa.Text(), nullable=True),
        sa.Column("latest_user_goal", sa.Text(), nullable=True),
        sa.Column("updated_at", sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_session_states_id"), "session_states", ["id"], unique=False)
    op.create_index(op.f("ix_session_states_project_id"), "session_states", ["project_id"], unique=False)
    op.create_index(op.f("ix_session_states_session_id"), "session_states", ["session_id"], unique=False)

    op.create_table(
        "conversation_turns",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("session_id", sa.String(), nullable=False),
        sa.Column("role", sa.String(), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("turn_index", sa.Integer(), nullable=False),
        sa.Column("importance_score", sa.String(), nullable=True),
        sa.Column("is_archived", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_conversation_turns_id"), "conversation_turns", ["id"], unique=False)
    op.create_index(op.f("ix_conversation_turns_is_archived"), "conversation_turns", ["is_archived"], unique=False)
    op.create_index(op.f("ix_conversation_turns_session_id"), "conversation_turns", ["session_id"], unique=False)
    op.create_index(op.f("ix_conversation_turns_turn_index"), "conversation_turns", ["turn_index"], unique=False)

    op.create_table(
        "conversation_summaries",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("session_id", sa.String(), nullable=False),
        sa.Column("project_id", sa.Integer(), nullable=False),
        sa.Column("summary_type", sa.Enum("window_summary", "phase_summary", "checkpoint", name="summarytype", native_enum=False), nullable=False),
        sa.Column("source_turn_start", sa.Integer(), nullable=True),
        sa.Column("source_turn_end", sa.Integer(), nullable=True),
        sa.Column("summary_text", sa.Text(), nullable=False),
        sa.Column("structured_delta_json", sa.Text(), nullable=True),
        sa.Column("importance_score", sa.String(), nullable=True),
        sa.Column("is_archived", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_conversation_summaries_id"), "conversation_summaries", ["id"], unique=False)
    op.create_index(op.f("ix_conversation_summaries_is_archived"), "conversation_summaries", ["is_archived"], unique=False)
    op.create_index(op.f("ix_conversation_summaries_project_id"), "conversation_summaries", ["project_id"], unique=False)
    op.create_index(op.f("ix_conversation_summaries_session_id"), "conversation_summaries", ["session_id"], unique=False)

    op.create_table(
        "memory_items",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("project_id", sa.Integer(), nullable=False),
        sa.Column("session_id", sa.String(), nullable=True),
        sa.Column("memory_type", sa.Enum("task_checkpoint", "preference", "conclusion", "filter_constraint", "note", name="memorytype", native_enum=False), nullable=False),
        sa.Column("title", sa.String(), nullable=False),
        sa.Column("summary_text", sa.Text(), nullable=False),
        sa.Column("structured_data_json", sa.Text(), nullable=True),
        sa.Column("source_summary_id", sa.Integer(), nullable=True),
        sa.Column("source_turn_ids", sa.Text(), nullable=True),
        sa.Column("importance_score", sa.String(), nullable=True),
        sa.Column("confidence", sa.String(), nullable=True),
        sa.Column("is_pinned", sa.Integer(), nullable=True),
        sa.Column("is_deleted", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=True),
        sa.Column("updated_at", sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"]),
        sa.ForeignKeyConstraint(["source_summary_id"], ["conversation_summaries.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_memory_items_id"), "memory_items", ["id"], unique=False)
    op.create_index(op.f("ix_memory_items_is_deleted"), "memory_items", ["is_deleted"], unique=False)
    op.create_index(op.f("ix_memory_items_is_pinned"), "memory_items", ["is_pinned"], unique=False)
    op.create_index(op.f("ix_memory_items_project_id"), "memory_items", ["project_id"], unique=False)
    op.create_index(op.f("ix_memory_items_session_id"), "memory_items", ["session_id"], unique=False)


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index(op.f("ix_memory_items_session_id"), table_name="memory_items")
    op.drop_index(op.f("ix_memory_items_project_id"), table_name="memory_items")
    op.drop_index(op.f("ix_memory_items_is_pinned"), table_name="memory_items")
    op.drop_index(op.f("ix_memory_items_is_deleted"), table_name="memory_items")
    op.drop_index(op.f("ix_memory_items_id"), table_name="memory_items")
    op.drop_table("memory_items")

    op.drop_index(op.f("ix_conversation_summaries_session_id"), table_name="conversation_summaries")
    op.drop_index(op.f("ix_conversation_summaries_project_id"), table_name="conversation_summaries")
    op.drop_index(op.f("ix_conversation_summaries_is_archived"), table_name="conversation_summaries")
    op.drop_index(op.f("ix_conversation_summaries_id"), table_name="conversation_summaries")
    op.drop_table("conversation_summaries")

    op.drop_index(op.f("ix_conversation_turns_turn_index"), table_name="conversation_turns")
    op.drop_index(op.f("ix_conversation_turns_session_id"), table_name="conversation_turns")
    op.drop_index(op.f("ix_conversation_turns_is_archived"), table_name="conversation_turns")
    op.drop_index(op.f("ix_conversation_turns_id"), table_name="conversation_turns")
    op.drop_table("conversation_turns")

    op.drop_index(op.f("ix_session_states_session_id"), table_name="session_states")
    op.drop_index(op.f("ix_session_states_project_id"), table_name="session_states")
    op.drop_index(op.f("ix_session_states_id"), table_name="session_states")
    op.drop_table("session_states")
