"""TASK-04/05 snapshot historical presentation metadata (additive).

Revision ID: 0002_snapshot_presentation
Revises: 0001_initial
Create Date: 2026-12-04

Adds the nullable ``presentation_json`` column to ``snapshot_ref``.  The
column stores immutable, per-snapshot presentation metadata (historical device
display names captured at snapshot time).  It is deliberately additive and
nullable so existing snapshots remain valid without it.
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0002_snapshot_presentation"
down_revision: str | None = "0001_initial"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    bind = op.get_bind()
    bind.execute(
        sa.text("ALTER TABLE snapshot_ref ADD COLUMN IF NOT EXISTS presentation_json JSONB")
    )


def downgrade() -> None:
    bind = op.get_bind()
    bind.execute(sa.text("ALTER TABLE snapshot_ref DROP COLUMN IF EXISTS presentation_json"))
