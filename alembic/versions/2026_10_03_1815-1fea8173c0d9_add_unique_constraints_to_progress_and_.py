"""Add unique constraints to progress and user_achievements

Revision ID: 1fea8173c0d9
Revises: a1b2c3d4e5f6
Create Date: 2026-10-03 18:15:10.000000

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '1fea8173c0d9'
down_revision = 'a1b2c3d4e5f6'
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table('progress', schema=None) as batch_op:
        batch_op.create_unique_constraint('uq_user_lesson_progress', ['user_id', 'lesson_id'])

    with op.batch_alter_table('user_achievements', schema=None) as batch_op:
        batch_op.create_unique_constraint('uq_user_achievement', ['user_id', 'achievement_id'])


def downgrade() -> None:
    with op.batch_alter_table('user_achievements', schema=None) as batch_op:
        batch_op.drop_constraint('uq_user_achievement', type_='unique')

    with op.batch_alter_table('progress', schema=None) as batch_op:
        batch_op.drop_constraint('uq_user_lesson_progress', type_='unique')
