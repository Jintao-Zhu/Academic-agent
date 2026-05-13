"""add_kg_tables

Revision ID: 7e3f41e82d11
Revises: 0cf90e1ce958
Create Date: 2026-04-21 00:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "7e3f41e82d11"
down_revision: Union[str, Sequence[str], None] = "0cf90e1ce958"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        "kg_entities",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("entity_type", sa.String(), nullable=False),
        sa.Column("display_name", sa.String(), nullable=False),
        sa.Column("canonical_name", sa.String(), nullable=False),
        sa.Column("aliases", sa.Text(), nullable=True),
        sa.Column("domain", sa.String(), nullable=True),
        sa.Column("version", sa.String(), nullable=True),
        sa.Column("meta_json", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=True),
        sa.Column("updated_at", sa.DateTime(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_kg_entities_id"), "kg_entities", ["id"], unique=False)
    op.create_index(op.f("ix_kg_entities_canonical_name"), "kg_entities", ["canonical_name"], unique=False)
    op.create_index(op.f("ix_kg_entities_entity_type"), "kg_entities", ["entity_type"], unique=False)

    op.create_table(
        "kg_statements",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("statement_type", sa.String(), nullable=False),
        sa.Column("subject_entity_id", sa.Integer(), nullable=True),
        sa.Column("predicate", sa.String(), nullable=False),
        sa.Column("object_entity_id", sa.Integer(), nullable=True),
        sa.Column("value_num", sa.String(), nullable=True),
        sa.Column("value_text", sa.Text(), nullable=True),
        sa.Column("unit", sa.String(), nullable=True),
        sa.Column("qualifiers_json", sa.Text(), nullable=True),
        sa.Column("paper_id", sa.Integer(), nullable=False),
        sa.Column("confidence", sa.String(), nullable=True),
        sa.Column("status", sa.String(), nullable=True),
        sa.Column("source_extraction_id", sa.Integer(), nullable=True),
        sa.Column("conflict_key", sa.String(), nullable=True),
        sa.Column("conflict_note", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=True),
        sa.Column("updated_at", sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(["object_entity_id"], ["kg_entities.id"]),
        sa.ForeignKeyConstraint(["paper_id"], ["papers.id"]),
        sa.ForeignKeyConstraint(["source_extraction_id"], ["paper_extractions.id"]),
        sa.ForeignKeyConstraint(["subject_entity_id"], ["kg_entities.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_kg_statements_id"), "kg_statements", ["id"], unique=False)
    op.create_index(op.f("ix_kg_statements_conflict_key"), "kg_statements", ["conflict_key"], unique=False)
    op.create_index(op.f("ix_kg_statements_paper_id"), "kg_statements", ["paper_id"], unique=False)
    op.create_index(op.f("ix_kg_statements_predicate"), "kg_statements", ["predicate"], unique=False)
    op.create_index(op.f("ix_kg_statements_status"), "kg_statements", ["status"], unique=False)
    op.create_index(op.f("ix_kg_statements_statement_type"), "kg_statements", ["statement_type"], unique=False)

    op.create_table(
        "kg_evidence_links",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("statement_id", sa.Integer(), nullable=False),
        sa.Column("paper_id", sa.Integer(), nullable=False),
        sa.Column("node_id", sa.Integer(), nullable=True),
        sa.Column("asset_id", sa.Integer(), nullable=True),
        sa.Column("page", sa.Integer(), nullable=True),
        sa.Column("snippet", sa.Text(), nullable=False),
        sa.Column("support_type", sa.String(), nullable=False),
        sa.Column("offset_start", sa.Integer(), nullable=True),
        sa.Column("offset_end", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(["asset_id"], ["assets.id"]),
        sa.ForeignKeyConstraint(["node_id"], ["document_nodes.id"]),
        sa.ForeignKeyConstraint(["paper_id"], ["papers.id"]),
        sa.ForeignKeyConstraint(["statement_id"], ["kg_statements.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_kg_evidence_links_id"), "kg_evidence_links", ["id"], unique=False)
    op.create_index(op.f("ix_kg_evidence_links_paper_id"), "kg_evidence_links", ["paper_id"], unique=False)
    op.create_index(op.f("ix_kg_evidence_links_statement_id"), "kg_evidence_links", ["statement_id"], unique=False)

    op.create_table(
        "kg_canonical_dictionary",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("entity_type", sa.String(), nullable=False),
        sa.Column("canonical_name", sa.String(), nullable=False),
        sa.Column("alias", sa.String(), nullable=False),
        sa.Column("version", sa.String(), nullable=True),
        sa.Column("is_builtin", sa.Integer(), nullable=True),
        sa.Column("meta_json", sa.Text(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_kg_canonical_dictionary_id"), "kg_canonical_dictionary", ["id"], unique=False)
    op.create_index(op.f("ix_kg_canonical_dictionary_alias"), "kg_canonical_dictionary", ["alias"], unique=False)
    op.create_index(op.f("ix_kg_canonical_dictionary_canonical_name"), "kg_canonical_dictionary", ["canonical_name"], unique=False)
    op.create_index(op.f("ix_kg_canonical_dictionary_entity_type"), "kg_canonical_dictionary", ["entity_type"], unique=False)


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index(op.f("ix_kg_canonical_dictionary_entity_type"), table_name="kg_canonical_dictionary")
    op.drop_index(op.f("ix_kg_canonical_dictionary_canonical_name"), table_name="kg_canonical_dictionary")
    op.drop_index(op.f("ix_kg_canonical_dictionary_alias"), table_name="kg_canonical_dictionary")
    op.drop_index(op.f("ix_kg_canonical_dictionary_id"), table_name="kg_canonical_dictionary")
    op.drop_table("kg_canonical_dictionary")

    op.drop_index(op.f("ix_kg_evidence_links_statement_id"), table_name="kg_evidence_links")
    op.drop_index(op.f("ix_kg_evidence_links_paper_id"), table_name="kg_evidence_links")
    op.drop_index(op.f("ix_kg_evidence_links_id"), table_name="kg_evidence_links")
    op.drop_table("kg_evidence_links")

    op.drop_index(op.f("ix_kg_statements_statement_type"), table_name="kg_statements")
    op.drop_index(op.f("ix_kg_statements_status"), table_name="kg_statements")
    op.drop_index(op.f("ix_kg_statements_predicate"), table_name="kg_statements")
    op.drop_index(op.f("ix_kg_statements_paper_id"), table_name="kg_statements")
    op.drop_index(op.f("ix_kg_statements_conflict_key"), table_name="kg_statements")
    op.drop_index(op.f("ix_kg_statements_id"), table_name="kg_statements")
    op.drop_table("kg_statements")

    op.drop_index(op.f("ix_kg_entities_entity_type"), table_name="kg_entities")
    op.drop_index(op.f("ix_kg_entities_canonical_name"), table_name="kg_entities")
    op.drop_index(op.f("ix_kg_entities_id"), table_name="kg_entities")
    op.drop_table("kg_entities")