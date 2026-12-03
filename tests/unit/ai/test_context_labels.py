"""TASK-08: frozen snapshot device label resolution (presentation + fallback)."""

from __future__ import annotations

import uuid

from app.modules.ai.context import _frozen_device_labels


def _device(device_id, kind: str, sequence: int) -> dict:
    return {"device_id": device_id, "kind": kind, "device_sequence": sequence}


def test_presentation_metadata_wins_for_frozen_labels():
    device_id = uuid.uuid4()
    labels = _frozen_device_labels(
        [_device(device_id, "PC", 1)],
        {str(device_id): {"display_name": "Main-Office-PC"}},
    )
    assert labels[str(device_id)] == "Main-Office-PC"


def test_legacy_snapshot_without_presentation_uses_generated_label():
    device_id = uuid.uuid4()
    labels = _frozen_device_labels([_device(device_id, "PC", 1)], None)
    assert labels[str(device_id)] == "PC-1"


def test_frozen_labels_cover_only_snapshot_devices():
    first = uuid.uuid4()
    second = uuid.uuid4()
    presentation = {
        str(first): {"display_name": "Main-Office-PC"},
        str(uuid.uuid4()): {"display_name": "Not-Captured"},
    }
    labels = _frozen_device_labels(
        [_device(first, "PC", 1), _device(second, "SERVER", 2)],
        presentation,
    )
    assert set(labels) == {str(first), str(second)}
    assert labels[str(second)] == "SERVER-2"
