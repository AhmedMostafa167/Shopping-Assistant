"""create the pgvector extension

The application used to run CREATE EXTENSION when each Uvicorn worker started. On a fresh
database the workers raced each other and most of them crashed, because IF NOT EXISTS is not
safe when two sessions run it at the same time. Migrations run once, before the workers start.

Revision ID: d5e230dd77e9
Revises: 2e2b6a5978d6
Create Date: 2026-11-29 12:00:00.000000

"""
from typing import Sequence, Union

from alembic import op

# revision identifiers, used by Alembic.
revision: str = 'd5e230dd77e9'
down_revision: Union[str, Sequence[str], None] = '2e2b6a5978d6'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")


def downgrade() -> None:
    """Downgrade schema.

    Deliberately left in place: dropping the extension would delete every embedding table.
    """
