"""Incremental migration evidence: 0001_initial -> 0002_snapshot_presentation.

The existing upgrade/downgrade test starts from an empty database, where
``0001_initial`` uses the current ``Base.metadata`` and already creates
``presentation_json``.  This test simulates an already-deployed 0001 database
whose ``snapshot_ref`` table has no presentation column, then runs the real
Alembic upgrade to ``head``.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest
import sqlalchemy as sa
from alembic import command
from alembic.config import Config
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import sessionmaker

from app.db.base import uuid7
from app.db.models import SnapshotRef
from app.modules.projects.service import create_project


def test_incremental_upgrade_0001_to_0002_adds_presentation_column(clean_engine, monkeypatch):
    root = Path(__file__).resolve().parents[3]
    factory = sessionmaker(bind=clean_engine, expire_on_commit=False)

    # A legacy snapshot row created while the column does not yet exist; its
    # presentation metadata is therefore SQL NULL after the upgrade.
    with factory() as session:
        project = create_project(session, name="Legacy Migration Lab")
        session.commit()
        canonical = json.dumps({"schema_version": "1.0.0"}, sort_keys=True, separators=(",", ":"))
        digest = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
        snapshot_id = uuid7()
        session.execute(
            sa.text(
                "INSERT INTO snapshot_ref "
                "(snapshot_id, project_id, base_state_revision, base_simulation_revision, "
                "schema_version, configuration_digest, configuration_json, canonical_json) "
                "VALUES (:snapshot_id, :project_id, :state_revision, :simulation_revision, "
                "'1.0.0', :digest, '{}'::jsonb, :canonical)"
            ),
            {
                "snapshot_id": str(snapshot_id),
                "project_id": str(project.project_id),
                "state_revision": project.state_revision,
                "simulation_revision": project.simulation_revision,
                "digest": digest,
                "canonical": canonical,
            },
        )
        session.commit()

    # Simulate the deployed 0001 state: column absent, revision stamped 0001.
    with clean_engine.begin() as connection:
        connection.execute(sa.text("DROP TABLE IF EXISTS alembic_version"))
        connection.execute(
            sa.text("ALTER TABLE snapshot_ref DROP COLUMN IF EXISTS presentation_json")
        )
        connection.execute(
            sa.text("CREATE TABLE alembic_version (version_num VARCHAR(32) NOT NULL)")
        )
        connection.execute(
            sa.text("INSERT INTO alembic_version (version_num) VALUES ('0001_initial')")
        )

    inspector = sa.inspect(clean_engine)
    assert "presentation_json" not in {col["name"] for col in inspector.get_columns("snapshot_ref")}

    monkeypatch.setenv("SYNTRA_DATABASE_URL", str(clean_engine.url))
    config = Config(str(root / "alembic.ini"))
    config.set_main_option("script_location", str(root / "migrations"))
    command.upgrade(config, "head")

    inspector = sa.inspect(clean_engine)
    columns = {col["name"]: col for col in inspector.get_columns("snapshot_ref")}
    assert "presentation_json" in columns
    assert columns["presentation_json"]["nullable"] is True
    assert isinstance(columns["presentation_json"]["type"], JSONB)
    with clean_engine.connect() as connection:
        assert (
            connection.execute(sa.text("SELECT version_num FROM alembic_version")).scalar_one()
            == "0002_snapshot_presentation"
        )

    # The snapshot immutability guard still rejects normal writes after upgrade.
    with pytest.raises(IntegrityError):
        with clean_engine.begin() as connection:
            connection.execute(
                sa.text(
                    "UPDATE snapshot_ref SET presentation_json = '{}'::jsonb "
                    "WHERE snapshot_id = :snapshot_id"
                ),
                {"snapshot_id": str(snapshot_id)},
            )

    # The legacy row remains valid and readable with NULL presentation metadata.
    with factory() as session:
        legacy = session.get(SnapshotRef, snapshot_id)
        assert legacy is not None
        assert legacy.presentation_json is None
        assert legacy.configuration_digest == digest
        assert legacy.configuration_json == {}
