"""add_reference_expansion_import

Revision ID: c3a7f2b9d8e1
Revises: b2f5aa9d4a11
Create Date: 2026-05-08 00:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "c3a7f2b9d8e1"
down_revision: Union[str, Sequence[str], None] = "b2f5aa9d4a11"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("papers", schema=None) as batch_op:
        batch_op.add_column(sa.Column("metadata_json", sa.Text(), nullable=True))

    op.create_table(
        "parsed_references",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("project_id", sa.Integer(), nullable=False),
        sa.Column("source_paper_id", sa.Integer(), nullable=False),
        sa.Column("raw_text", sa.Text(), nullable=False),
        sa.Column("title", sa.String(), nullable=True),
        sa.Column("authors_json", sa.Text(), nullable=True),
        sa.Column("year", sa.Integer(), nullable=True),
        sa.Column("doi", sa.String(), nullable=True),
        sa.Column("arxiv_id", sa.String(), nullable=True),
        sa.Column("parse_status", sa.String(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"]),
        sa.ForeignKeyConstraint(["source_paper_id"], ["papers.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_parsed_references_id"), "parsed_references", ["id"], unique=False)
    op.create_index(op.f("ix_parsed_references_project_id"), "parsed_references", ["project_id"], unique=False)
    op.create_index(op.f("ix_parsed_references_source_paper_id"), "parsed_references", ["source_paper_id"], unique=False)
    op.create_index(op.f("ix_parsed_references_arxiv_id"), "parsed_references", ["arxiv_id"], unique=False)

    op.create_table(
        "reference_candidates",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("project_id", sa.Integer(), nullable=False),
        sa.Column("source_paper_id", sa.Integer(), nullable=False),
        sa.Column("parsed_reference_id", sa.Integer(), nullable=False),
        sa.Column("arxiv_id", sa.String(), nullable=True),
        sa.Column("title", sa.String(), nullable=True),
        sa.Column("authors_json", sa.Text(), nullable=True),
        sa.Column("summary", sa.Text(), nullable=True),
        sa.Column("published_at", sa.DateTime(), nullable=True),
        sa.Column("updated_at", sa.DateTime(), nullable=True),
        sa.Column("categories_json", sa.Text(), nullable=True),
        sa.Column("abs_url", sa.String(), nullable=True),
        sa.Column("pdf_url", sa.String(), nullable=True),
        sa.Column("doi", sa.String(), nullable=True),
        sa.Column("license", sa.String(), nullable=True),
        sa.Column("source", sa.String(), nullable=True),
        sa.Column("match_confidence", sa.String(), nullable=True),
        sa.Column("match_status", sa.String(), nullable=True),
        sa.Column("is_selected_default", sa.Integer(), nullable=True),
        sa.Column("import_status", sa.String(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=True),
        sa.Column("imported_at", sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(["parsed_reference_id"], ["parsed_references.id"]),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"]),
        sa.ForeignKeyConstraint(["source_paper_id"], ["papers.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_reference_candidates_id"), "reference_candidates", ["id"], unique=False)
    op.create_index(op.f("ix_reference_candidates_project_id"), "reference_candidates", ["project_id"], unique=False)
    op.create_index(op.f("ix_reference_candidates_source_paper_id"), "reference_candidates", ["source_paper_id"], unique=False)
    op.create_index(op.f("ix_reference_candidates_parsed_reference_id"), "reference_candidates", ["parsed_reference_id"], unique=False)
    op.create_index(op.f("ix_reference_candidates_arxiv_id"), "reference_candidates", ["arxiv_id"], unique=False)

    op.create_table(
        "reference_import_jobs",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("project_id", sa.Integer(), nullable=False),
        sa.Column("source_paper_id", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(), nullable=True),
        sa.Column("total_references", sa.Integer(), nullable=True),
        sa.Column("matched_count", sa.Integer(), nullable=True),
        sa.Column("imported_count", sa.Integer(), nullable=True),
        sa.Column("failed_count", sa.Integer(), nullable=True),
        sa.Column("options_json", sa.Text(), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=True),
        sa.Column("updated_at", sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"]),
        sa.ForeignKeyConstraint(["source_paper_id"], ["papers.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_reference_import_jobs_id"), "reference_import_jobs", ["id"], unique=False)
    op.create_index(op.f("ix_reference_import_jobs_project_id"), "reference_import_jobs", ["project_id"], unique=False)
    op.create_index(op.f("ix_reference_import_jobs_source_paper_id"), "reference_import_jobs", ["source_paper_id"], unique=False)

    op.create_table(
        "paper_reference_edges",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("project_id", sa.Integer(), nullable=False),
        sa.Column("source_paper_id", sa.Integer(), nullable=False),
        sa.Column("target_paper_id", sa.Integer(), nullable=False),
        sa.Column("parsed_reference_id", sa.Integer(), nullable=True),
        sa.Column("reference_candidate_id", sa.Integer(), nullable=True),
        sa.Column("relation_type", sa.String(), nullable=True),
        sa.Column("confidence", sa.String(), nullable=True),
        sa.Column("source", sa.String(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(["parsed_reference_id"], ["parsed_references.id"]),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"]),
        sa.ForeignKeyConstraint(["reference_candidate_id"], ["reference_candidates.id"]),
        sa.ForeignKeyConstraint(["source_paper_id"], ["papers.id"]),
        sa.ForeignKeyConstraint(["target_paper_id"], ["papers.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_paper_reference_edges_id"), "paper_reference_edges", ["id"], unique=False)
    op.create_index(op.f("ix_paper_reference_edges_project_id"), "paper_reference_edges", ["project_id"], unique=False)
    op.create_index(op.f("ix_paper_reference_edges_source_paper_id"), "paper_reference_edges", ["source_paper_id"], unique=False)
    op.create_index(op.f("ix_paper_reference_edges_target_paper_id"), "paper_reference_edges", ["target_paper_id"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_paper_reference_edges_target_paper_id"), table_name="paper_reference_edges")
    op.drop_index(op.f("ix_paper_reference_edges_source_paper_id"), table_name="paper_reference_edges")
    op.drop_index(op.f("ix_paper_reference_edges_project_id"), table_name="paper_reference_edges")
    op.drop_index(op.f("ix_paper_reference_edges_id"), table_name="paper_reference_edges")
    op.drop_table("paper_reference_edges")

    op.drop_index(op.f("ix_reference_import_jobs_source_paper_id"), table_name="reference_import_jobs")
    op.drop_index(op.f("ix_reference_import_jobs_project_id"), table_name="reference_import_jobs")
    op.drop_index(op.f("ix_reference_import_jobs_id"), table_name="reference_import_jobs")
    op.drop_table("reference_import_jobs")

    op.drop_index(op.f("ix_reference_candidates_arxiv_id"), table_name="reference_candidates")
    op.drop_index(op.f("ix_reference_candidates_parsed_reference_id"), table_name="reference_candidates")
    op.drop_index(op.f("ix_reference_candidates_source_paper_id"), table_name="reference_candidates")
    op.drop_index(op.f("ix_reference_candidates_project_id"), table_name="reference_candidates")
    op.drop_index(op.f("ix_reference_candidates_id"), table_name="reference_candidates")
    op.drop_table("reference_candidates")

    op.drop_index(op.f("ix_parsed_references_arxiv_id"), table_name="parsed_references")
    op.drop_index(op.f("ix_parsed_references_source_paper_id"), table_name="parsed_references")
    op.drop_index(op.f("ix_parsed_references_project_id"), table_name="parsed_references")
    op.drop_index(op.f("ix_parsed_references_id"), table_name="parsed_references")
    op.drop_table("parsed_references")

    with op.batch_alter_table("papers", schema=None) as batch_op:
        batch_op.drop_column("metadata_json")
