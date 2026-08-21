"""add last_observed_status to availability_state

Revision ID: 0002_last_observed_status
Revises: 0001_initial
Create Date: 2026-08-21 06:07:55.233041

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '0002_last_observed_status'
down_revision: Union[str, Sequence[str], None] = '0001_initial'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    with op.batch_alter_table('availability_state', schema=None) as batch_op:
        batch_op.add_column(sa.Column('last_observed_status', sa.Enum('AVAILABLE', 'SOLD_OUT', 'NOT_OPEN', 'CLOSED', 'UNKNOWN', 'ERROR', name='availabilitystatus', native_enum=False), nullable=True))



def downgrade() -> None:
    """Downgrade schema."""
    with op.batch_alter_table('availability_state', schema=None) as batch_op:
        batch_op.drop_column('last_observed_status')

