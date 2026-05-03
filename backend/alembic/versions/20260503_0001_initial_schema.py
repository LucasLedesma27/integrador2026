"""Esquema inicial completo (ERD food_store v5).

Revision ID: 20260503_0001
Revises:
Create Date: 2026-05-03

"""

from typing import Sequence, Union

import app.models  # noqa: F401 — registrar metadata
from alembic import op

from app.db.base import Base

revision: str = "20260503_0001"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    Base.metadata.create_all(bind=bind)


def downgrade() -> None:
    bind = op.get_bind()
    Base.metadata.drop_all(bind=bind)
