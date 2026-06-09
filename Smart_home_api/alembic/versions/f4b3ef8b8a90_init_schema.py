"""init schema

Revision ID: f4b3ef8b8a90
Revises: 
Create Date: 2026-06-07 17:36:36.987886

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = 'f4b3ef8b8a90'
down_revision: Union[str, Sequence[str], None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table('users',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('email', sa.String(), nullable=False),
        sa.Column('role', sa.Enum('admin', 'user', name='userrole'), nullable=False),
        sa.Column('password', sa.String(), nullable=False),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('email')
    )
    op.create_table('devices',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('name', sa.String(), nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(['user_id'], ['users.id']),
        sa.PrimaryKeyConstraint('id')
    )
    op.drop_table('commands')
    op.create_table('commands',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('command_name', sa.String(), nullable=False),
        sa.Column('device_id', sa.Integer(), nullable=False),
        sa.Column('use_protocol', sa.Boolean(), nullable=False),
        sa.Column('address', sa.String(), nullable=True),
        sa.Column('command', sa.String(), nullable=True),
        sa.Column('raw_data', sa.Text(), nullable=True),
        sa.ForeignKeyConstraint(['device_id'], ['devices.id']),
        sa.PrimaryKeyConstraint('id')
    )


def downgrade() -> None:
    op.drop_table('commands')
    op.create_table('commands',
        sa.Column('command_name', sa.String(), nullable=False),
        sa.Column('raw_data', postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.PrimaryKeyConstraint('command_name')
    )
    op.drop_table('devices')
    sa.Enum(name='userrole').drop(op.get_bind())
    op.drop_table('users')
