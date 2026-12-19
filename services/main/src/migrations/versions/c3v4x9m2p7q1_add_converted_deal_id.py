"""add converted_deal_id to leads

Revision ID: c3v4x9m2p7q1
Revises: 1a2b3c
Create Date: 2026-12-18 00:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'c3v4x9m2p7q1'
down_revision: Union[str, None] = '1a2b3c'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column('leads', sa.Column('converted_deal_id', sa.Integer(), nullable=True))
    op.create_foreign_key('fk_leads_converted_deal_id', 'leads', 'deals', ['converted_deal_id'], ['id'])
    op.create_index(op.f('ix_leads_converted_deal_id'), 'leads', ['converted_deal_id'], unique=False)


def downgrade() -> None:
    op.drop_index(op.f('ix_leads_converted_deal_id'), table_name='leads')
    op.drop_constraint('fk_leads_converted_deal_id', 'leads', type_='foreignkey')
    op.drop_column('leads', 'converted_deal_id')
