"""initial schema

Revision ID: 0001_initial
Revises:
Create Date: 2026-08-21

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

import app.db.types

# revision identifiers, used by Alembic.
revision: str = '0001_initial'
down_revision: Union[str, Sequence[str], None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table('area',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('code', sa.Enum('GANGNAM', 'HONGDAE', name='areacode', native_enum=False), nullable=False),
    sa.Column('name', sa.String(length=50), nullable=False),
    sa.Column('created_at', app.db.types.TZDateTime(), nullable=False),
    sa.Column('updated_at', app.db.types.TZDateTime(), nullable=False),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('code')
    )
    op.create_table('cafe',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('area_id', sa.Integer(), nullable=False),
    sa.Column('name', sa.String(length=200), nullable=False),
    sa.Column('adapter_key', sa.String(length=100), nullable=False),
    sa.Column('reservation_url', sa.String(length=500), nullable=True),
    sa.Column('created_at', app.db.types.TZDateTime(), nullable=False),
    sa.Column('updated_at', app.db.types.TZDateTime(), nullable=False),
    sa.ForeignKeyConstraint(['area_id'], ['area.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('adapter_key'),
    sa.UniqueConstraint('area_id', 'name', name='uq_cafe_area_name')
    )
    op.create_table('program',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('cafe_id', sa.Integer(), nullable=False),
    sa.Column('name', sa.String(length=200), nullable=False),
    sa.Column('external_id', sa.String(length=200), nullable=True),
    sa.Column('booking_url', sa.String(length=500), nullable=True),
    sa.Column('created_at', app.db.types.TZDateTime(), nullable=False),
    sa.Column('updated_at', app.db.types.TZDateTime(), nullable=False),
    sa.ForeignKeyConstraint(['cafe_id'], ['cafe.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('cafe_id', 'name', name='uq_program_cafe_name')
    )
    op.create_table('source_health',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('cafe_id', sa.Integer(), nullable=False),
    sa.Column('status', sa.Enum('OK', 'ERROR', 'UNKNOWN', name='sourcehealthstatus', native_enum=False), nullable=False),
    sa.Column('last_checked_at', app.db.types.TZDateTime(), nullable=True),
    sa.Column('last_success_at', app.db.types.TZDateTime(), nullable=True),
    sa.Column('last_error_at', app.db.types.TZDateTime(), nullable=True),
    sa.Column('last_error_message', sa.String(length=500), nullable=True),
    sa.Column('consecutive_failure_count', sa.Integer(), nullable=False),
    sa.Column('created_at', app.db.types.TZDateTime(), nullable=False),
    sa.Column('updated_at', app.db.types.TZDateTime(), nullable=False),
    sa.ForeignKeyConstraint(['cafe_id'], ['cafe.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('cafe_id')
    )
    op.create_table('session',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('program_id', sa.Integer(), nullable=False),
    sa.Column('session_date', sa.Date(), nullable=False),
    sa.Column('start_time', sa.Time(), nullable=False),
    sa.Column('external_id', sa.String(length=200), nullable=True),
    sa.Column('created_at', app.db.types.TZDateTime(), nullable=False),
    sa.Column('updated_at', app.db.types.TZDateTime(), nullable=False),
    sa.ForeignKeyConstraint(['program_id'], ['program.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('program_id', 'session_date', 'start_time', name='uq_session_program_date_time')
    )
    op.create_table('watch_rule',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('name', sa.String(length=200), nullable=True),
    sa.Column('cafe_id', sa.Integer(), nullable=False),
    sa.Column('program_id', sa.Integer(), nullable=False),
    sa.Column('party_size', sa.Integer(), nullable=True),
    sa.Column('priority', sa.Enum('P1', 'P2', 'P3', name='watchpriority', native_enum=False), nullable=False),
    sa.Column('status', sa.Enum('ACTIVE', 'PAUSED', name='watchstatus', native_enum=False), nullable=False),
    sa.Column('notify_browser', sa.Boolean(), nullable=False),
    sa.Column('notify_sound', sa.Boolean(), nullable=False),
    sa.Column('notify_discord', sa.Boolean(), nullable=False),
    sa.Column('repeat_while_available', sa.Boolean(), nullable=False),
    sa.Column('repeat_interval_seconds', sa.Integer(), nullable=False),
    sa.Column('alert_on_initial_available', sa.Boolean(), nullable=False),
    sa.Column('last_checked_at', app.db.types.TZDateTime(), nullable=True),
    sa.Column('last_successful_check_at', app.db.types.TZDateTime(), nullable=True),
    sa.Column('last_notification_at', app.db.types.TZDateTime(), nullable=True),
    sa.Column('created_at', app.db.types.TZDateTime(), nullable=False),
    sa.Column('updated_at', app.db.types.TZDateTime(), nullable=False),
    sa.ForeignKeyConstraint(['cafe_id'], ['cafe.id'], ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['program_id'], ['program.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_table('availability_episode',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('session_id', sa.Integer(), nullable=False),
    sa.Column('opened_at', app.db.types.TZDateTime(), nullable=False),
    sa.Column('closed_at', app.db.types.TZDateTime(), nullable=True),
    sa.Column('closed_by_status', sa.Enum('AVAILABLE', 'SOLD_OUT', 'NOT_OPEN', 'CLOSED', 'UNKNOWN', 'ERROR', name='availabilitystatus', native_enum=False), nullable=True),
    sa.Column('opened_from_status', sa.Enum('AVAILABLE', 'SOLD_OUT', 'NOT_OPEN', 'CLOSED', 'UNKNOWN', 'ERROR', name='availabilitystatus', native_enum=False), nullable=True),
    sa.Column('last_observed_status', sa.Enum('AVAILABLE', 'SOLD_OUT', 'NOT_OPEN', 'CLOSED', 'UNKNOWN', 'ERROR', name='availabilitystatus', native_enum=False), nullable=True),
    sa.Column('last_notified_at', app.db.types.TZDateTime(), nullable=True),
    sa.Column('notes', sa.String(length=500), nullable=True),
    sa.Column('created_at', app.db.types.TZDateTime(), nullable=False),
    sa.Column('updated_at', app.db.types.TZDateTime(), nullable=False),
    sa.ForeignKeyConstraint(['session_id'], ['session.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id')
    )
    with op.batch_alter_table('availability_episode', schema=None) as batch_op:
        batch_op.create_index('ix_availability_episode_session', ['session_id'], unique=False)
        batch_op.create_index('uq_availability_episode_open_per_session', ['session_id'], unique=True, sqlite_where=sa.text('closed_at IS NULL'))

    op.create_table('availability_state',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('session_id', sa.Integer(), nullable=False),
    sa.Column('status', sa.Enum('AVAILABLE', 'SOLD_OUT', 'NOT_OPEN', 'CLOSED', 'UNKNOWN', 'ERROR', name='availabilitystatus', native_enum=False), nullable=False),
    sa.Column('observed_at', app.db.types.TZDateTime(), nullable=False),
    sa.Column('last_checked_at', app.db.types.TZDateTime(), nullable=True),
    sa.Column('last_successful_check_at', app.db.types.TZDateTime(), nullable=True),
    sa.Column('last_available_at', app.db.types.TZDateTime(), nullable=True),
    sa.Column('consecutive_failure_count', sa.Integer(), nullable=False),
    sa.Column('created_at', app.db.types.TZDateTime(), nullable=False),
    sa.Column('updated_at', app.db.types.TZDateTime(), nullable=False),
    sa.ForeignKeyConstraint(['session_id'], ['session.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('session_id')
    )
    op.create_table('watch_target',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('watch_rule_id', sa.Integer(), nullable=False),
    sa.Column('session_id', sa.Integer(), nullable=False),
    sa.Column('created_at', app.db.types.TZDateTime(), nullable=False),
    sa.Column('updated_at', app.db.types.TZDateTime(), nullable=False),
    sa.ForeignKeyConstraint(['session_id'], ['session.id'], ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['watch_rule_id'], ['watch_rule.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('watch_rule_id', 'session_id', name='uq_watch_target_rule_session')
    )
    op.create_table('notification_event',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('watch_rule_id', sa.Integer(), nullable=False),
    sa.Column('availability_episode_id', sa.Integer(), nullable=True),
    sa.Column('channel', sa.Enum('BROWSER', 'SOUND', 'DISCORD', name='notificationchannel', native_enum=False), nullable=False),
    sa.Column('event_type', sa.Enum('CANCELLATION_DETECTED', 'INITIAL_AVAILABLE', 'REPEAT_WHILE_AVAILABLE', 'TEST', name='notificationeventtype', native_enum=False), nullable=False),
    sa.Column('status', sa.Enum('PENDING', 'SENT', 'FAILED', name='notificationstatus', native_enum=False), nullable=False),
    sa.Column('sent_at', app.db.types.TZDateTime(), nullable=True),
    sa.Column('error_message', sa.String(length=500), nullable=True),
    sa.Column('created_at', app.db.types.TZDateTime(), nullable=False),
    sa.Column('updated_at', app.db.types.TZDateTime(), nullable=False),
    sa.ForeignKeyConstraint(['availability_episode_id'], ['availability_episode.id'], ondelete='SET NULL'),
    sa.ForeignKeyConstraint(['watch_rule_id'], ['watch_rule.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id')
    )
    with op.batch_alter_table('notification_event', schema=None) as batch_op:
        batch_op.create_index('ix_notification_event_episode', ['availability_episode_id'], unique=False)
        batch_op.create_index('ix_notification_event_rule', ['watch_rule_id'], unique=False)



def downgrade() -> None:
    """Downgrade schema."""
    with op.batch_alter_table('notification_event', schema=None) as batch_op:
        batch_op.drop_index('ix_notification_event_rule')
        batch_op.drop_index('ix_notification_event_episode')

    op.drop_table('notification_event')
    op.drop_table('watch_target')
    op.drop_table('availability_state')
    with op.batch_alter_table('availability_episode', schema=None) as batch_op:
        batch_op.drop_index('uq_availability_episode_open_per_session', sqlite_where=sa.text('closed_at IS NULL'))
        batch_op.drop_index('ix_availability_episode_session')

    op.drop_table('availability_episode')
    op.drop_table('watch_rule')
    op.drop_table('session')
    op.drop_table('source_health')
    op.drop_table('program')
    op.drop_table('cafe')
    op.drop_table('area')
