"""add password_hash and require email (TASK-5.2)

Revision ID: f3a7c9e21b44
Revises: 6dcbb9ebbcb8
Create Date: 2026-08-03 00:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'f3a7c9e21b44'
down_revision: Union[str, None] = '6dcbb9ebbcb8'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

# Breaking schema change (DATABASE.md §5.1, TASK-5.2): the confirmed
# account-based auth decision requires `email` to be not-null+unique and
# adds a required `password_hash`. No real account-based rows exist yet —
# only anonymous-session rows from the superseded design, several of which
# are still referenced (`ON DELETE RESTRICT`) by dev-only questionnaire/
# image/analysis/payment/report rows accumulated during development.
# Deleting them would cascade-fail against those FKs, so pre-existing rows
# are backfilled with a generated-unique placeholder email and an
# unusable password hash instead of being dropped — nobody could ever
# have signed into an anonymous-session row anyway, so this loses no real
# account, only satisfies the new constraint for dev data that predates
# this decision.
_PLACEHOLDER_HASH = "!unusable"


def upgrade() -> None:
    op.add_column('users', sa.Column('password_hash', sa.Text(), nullable=True))
    op.execute(
        f"UPDATE users SET password_hash = '{_PLACEHOLDER_HASH}' WHERE password_hash IS NULL"
    )
    op.execute(
        "UPDATE users SET email = 'user-' || id || '@placeholder.invalid' WHERE email IS NULL"
    )
    op.alter_column('users', 'password_hash', existing_type=sa.Text(), nullable=False)
    op.alter_column('users', 'email', existing_type=sa.Text(), nullable=False)


def downgrade() -> None:
    op.alter_column('users', 'email', existing_type=sa.Text(), nullable=True)
    op.drop_column('users', 'password_hash')
