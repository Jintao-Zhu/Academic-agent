"""add_vector_document_asset_fields

Revision ID: 0cf90e1ce958
Revises: 4053911f0d1a
Create Date: 2026-03-23 09:58:55.674107

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '0cf90e1ce958'
down_revision: Union[str, Sequence[str], None] = '4053911f0d1a'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    with op.batch_alter_table('vector_documents', schema=None) as batch_op:
        batch_op.add_column(sa.Column('asset_id', sa.Integer(), nullable=True))
        batch_op.add_column(sa.Column('source_type', sa.String(), nullable=True))
        batch_op.add_column(sa.Column('caption', sa.Text(), nullable=True))
        batch_op.create_foreign_key('fk_vecdoc_asset', 'assets', ['asset_id'], ['id'])


def downgrade() -> None:
    """Downgrade schema."""
    with op.batch_alter_table('vector_documents', schema=None) as batch_op:
        batch_op.drop_constraint('fk_vecdoc_asset', type_='foreignkey')
        batch_op.drop_column('caption')
        batch_op.drop_column('source_type')
        batch_op.drop_column('asset_id')
