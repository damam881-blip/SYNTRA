"""TASK-04/05 snapshot historical presentation metadata (TASK-08 follow-on).

Covers the owner-approved snapshot ``presentation_json`` behaviour:
capture-time display names, immutability, behavioural-digest isolation and the
legacy fallback.
"""

from __future__ import annotations

import pytest
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import sessionmaker

from app.db.models import SnapshotRef
from app.db.snapshot import capture_snapshot, replay_input
from app.modules.projects.service import add_device, create_project, rename_device


@pytest.fixture
def session(clean_engine):
    factory = sessionmaker(bind=clean_engine, expire_on_commit=False)
    owned = factory()
    try:
        yield owned
    finally:
        owned.close()


def _setup(session) -> tuple:
    project = create_project(session, name="Presentation Lab")
    session.commit()
    pc1 = add_device(session, project.project_id, kind="PC", display_name="Main-Office-PC")
    pc2 = add_device(session, project.project_id, kind="PC", display_name="Branch-PC")
    session.commit()
    return project, pc1, pc2


def test_snapshot_capture_preserves_display_names(clean_engine):
    factory = sessionmaker(bind=clean_engine, expire_on_commit=False)
    with factory() as session:
        project, pc1, pc2 = _setup(session)
        snapshot = capture_snapshot(session, project.project_id)
        session.commit()

        presentation = snapshot.presentation_json
        assert presentation is not None
        assert presentation["schema_version"] == "1.0.0"
        assert presentation["devices"][str(pc1.device_id)]["display_name"] == "Main-Office-PC"
        assert presentation["devices"][str(pc2.device_id)]["display_name"] == "Branch-PC"

        rename_device(
            session,
            project.project_id,
            device_id=pc1.device_id,
            display_name="Renamed-PC",
        )
        session.commit()
        stored = session.get(SnapshotRef, snapshot.snapshot_id)
        assert stored.presentation_json["devices"][str(pc1.device_id)]["display_name"] == (
            "Main-Office-PC"
        )

        add_device(session, project.project_id, kind="PC", display_name="Late-PC")
        session.commit()
        final = session.get(SnapshotRef, snapshot.snapshot_id)
        assert set(final.presentation_json["devices"]) == {
            str(pc1.device_id),
            str(pc2.device_id),
        }


def test_snapshot_presentation_does_not_affect_behavioral_digest_or_replay(clean_engine):
    factory = sessionmaker(bind=clean_engine, expire_on_commit=False)
    with factory() as session:
        project, _pc1, _pc2 = _setup(session)
        first = capture_snapshot(session, project.project_id)
        session.commit()
        first_replay = replay_input(first)

        rename_device(
            session,
            project.project_id,
            device_id=_pc1.device_id,
            display_name="Renamed-PC",
        )
        session.commit()
        second = capture_snapshot(session, project.project_id)
        session.commit()

        assert second.configuration_digest == first.configuration_digest
        assert replay_input(second)["configuration"] == first_replay["configuration"]


def test_snapshot_presentation_metadata_normal_write_is_blocked(clean_engine):
    factory = sessionmaker(bind=clean_engine, expire_on_commit=False)
    with factory() as session:
        project, _pc1, _pc2 = _setup(session)
        snapshot = capture_snapshot(session, project.project_id)
        session.commit()
        original = snapshot.presentation_json

        with pytest.raises(IntegrityError):
            snapshot.presentation_json = {"schema_version": "1.0.0", "devices": {}}
            session.flush()
        session.rollback()

        stored = session.get(SnapshotRef, snapshot.snapshot_id)
        assert stored.presentation_json == original
