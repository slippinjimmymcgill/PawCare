"""add_bird_species_enum

Task: P1-BE-008.

Adds ``bird`` to the PostgreSQL ``species`` enum for databases created before
the companion-bird scope expansion. Fresh databases get the full enum directly
from ``Base.metadata.create_all()`` / the model definition, so this migration is
a no-op when the type does not exist yet.

Revision ID: f3a9c2d1b045
Revises: c4a1f0b2d3e5
Create Date: 2026-12-11 00:00:00.000000
"""

from alembic import op

# revision identifiers, used by Alembic.
revision = "f3a9c2d1b045"
down_revision = "c4a1f0b2d3e5"
branch_labels = None
depends_on = None


def upgrade() -> None:
    if op.get_context().dialect.name != "postgresql":
        return
    op.execute(
        """
        DO $$
        BEGIN
            IF EXISTS (SELECT 1 FROM pg_type WHERE typname = 'species') THEN
                ALTER TYPE species ADD VALUE IF NOT EXISTS 'bird';
            END IF;
        END
        $$;
        """
    )


def downgrade() -> None:
    # PostgreSQL cannot remove a value from an existing enum type safely.
    pass
