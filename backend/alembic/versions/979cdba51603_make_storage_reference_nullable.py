"""make uploaded_images.storage_reference nullable for rejected uploads

Revision ID: 979cdba51603
Revises: f3a7c9e21b44
Create Date: 2026-08-04 00:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '979cdba51603'
down_revision: Union[str, None] = 'f3a7c9e21b44'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

# Client-directed change: a rejected upload's file is no longer written to
# the storage backend at all (previously every upload — valid or rejected
# — was stored). Only `valid`/`pending` rows still require a
# `storage_reference`; existing `rejected` rows keep whatever reference
# they already had (their file isn't deleted retroactively), and their
# `storage_reference` is left untouched by this migration.
_CHECK_NAME = "ck_uploaded_images_storage_reference_required_unless_rejected"


def upgrade() -> None:
    op.alter_column(
        'uploaded_images', 'storage_reference', existing_type=sa.Text(), nullable=True
    )
    op.create_check_constraint(
        _CHECK_NAME,
        'uploaded_images',
        "validation_status = 'rejected' OR storage_reference IS NOT NULL",
    )


def downgrade() -> None:
    op.drop_constraint(_CHECK_NAME, 'uploaded_images', type_='check')
    # `storage_reference <> ''` (ck_uploaded_images_storage_reference_not_empty)
    # forbids an empty string, so a NULL row from a rejected upload with no
    # file needs a non-empty placeholder to satisfy the restored NOT NULL
    # constraint — there is no real file to point back at.
    op.execute(
        "UPDATE uploaded_images SET storage_reference = 'unavailable/no-file-stored' "
        "WHERE storage_reference IS NULL"
    )
    op.alter_column(
        'uploaded_images', 'storage_reference', existing_type=sa.Text(), nullable=False
    )
