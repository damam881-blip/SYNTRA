"""TASK-08 AI Gateway API integration tests (PostgreSQL-backed)."""

from __future__ import annotations

import uuid

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.api.v1.router import api_v1_router
from app.core.error_handlers import register_error_handlers
from app.core.middleware import RequestIDMiddleware
from app.db.base import uuid7
from app.db.models import SnapshotRef
from app.db.session import create_session_factory
from app.modules.ai.context import build_context
from app.modules.ai.contracts import AIContextScope, AIRequest, AITaskType


@pytest.fixture
def client(clean_engine):
    test_app = FastAPI()
    test_app.state.session_factory = create_session_factory(clean_engine)
    test_app.add_middleware(RequestIDMiddleware)
    register_error_handlers(test_app)
    test_app.include_router(api_v1_router, prefix="/api/v1")
    with TestClient(test_app) as test_client:
        yield test_client


def _prepare_network(client, *, second_address: str):
    """Create two connected PCs; the second address decides routability."""
    r = client.post("/api/v1/projects", json={"name": "AI Lab"})
    assert r.status_code == 201
    project_id = r.json()["data"]["project"]["project_id"]
    etag = r.headers["ETag"]

    r = client.post(
        f"/api/v1/projects/{project_id}/devices",
        json={"kind": "PC", "display_name": "PC-A"},
        headers={"If-Match": etag},
    )
    assert r.status_code == 201
    etag = r.headers["ETag"]
    doc = r.json()["data"]
    pc_a = doc["devices"][0]["device_id"]
    iface_a = doc["interfaces"][0]["interface_id"]

    r = client.post(
        f"/api/v1/projects/{project_id}/devices",
        json={"kind": "PC", "display_name": "PC-B"},
        headers={"If-Match": etag},
    )
    assert r.status_code == 201
    etag = r.headers["ETag"]
    doc = r.json()["data"]
    pc_b = doc["devices"][1]["device_id"]
    iface_b = doc["interfaces"][1]["interface_id"]

    for interface_id, address in (
        (iface_a, "192.168.10.10"),
        (iface_b, second_address),
    ):
        r = client.put(
            f"/api/v1/projects/{project_id}/interfaces/{interface_id}/ipv4",
            json={"address": address, "prefix_length": 24},
            headers={"If-Match": etag},
        )
        assert r.status_code == 200
        etag = r.headers["ETag"]

    r = client.post(
        f"/api/v1/projects/{project_id}/connections",
        json={
            "interface_a_id": iface_a,
            "interface_b_id": iface_b,
            "cable_type": "GENERIC_ETHERNET",
        },
        headers={"If-Match": etag},
    )
    assert r.status_code == 201
    etag = r.headers["ETag"]
    return project_id, etag, pc_a, pc_b


def _run_ping(client, project_id, etag, pc_a, pc_b) -> dict:
    test_id = str(uuid7())
    response = client.post(
        f"/api/v1/projects/{project_id}/ping-tests",
        json={
            "test_id": test_id,
            "source_device_id": pc_a,
            "destination_device_id": pc_b,
        },
        headers={"If-Match": etag},
    )
    assert response.status_code == 201
    return response.json()["data"]


def _ai_payload(**overrides) -> dict:
    values = {
        "request_id": str(uuid7()),
        "question": "Why did the ping fail?",
    }
    values.update(overrides)
    return values


def test_troubleshooting_returns_grounded_failure_evidence(client):
    project_id, etag, pc_a, pc_b = _prepare_network(client, second_address="192.168.20.20")
    ping = _run_ping(client, project_id, etag, pc_a, pc_b)
    assert ping["aggregate_outcome"] == "FAILURE"

    response = client.post(
        "/api/v1/ai-requests",
        json=_ai_payload(
            task_type="TROUBLESHOOTING",
            context_scope="SIMULATION",
            project_id=project_id,
            test_id=ping["test_id"],
        ),
    )
    assert response.status_code == 200
    body = response.json()["data"]
    assert body["status"] == "OK"
    assert body["grounding"]["aggregate_outcome"] == "FAILURE"
    assert body["grounding"]["test_id"] == ping["test_id"]
    assert body["grounding"]["snapshot_id"] == ping["snapshot_ref"]["snapshot_id"]
    assert body["grounding"]["evidence_freshness"] == "CURRENT"
    assert body["troubleshooting_steps"]

    recorded = {item["code"] for item in ping["diagnostics"] if item["is_primary"]}
    assert body["grounding"]["diagnostic_codes"]
    assert set(body["grounding"]["diagnostic_codes"]) <= recorded
    assert body["grounding"]["warning_codes"] == [
        item["code"] for item in ping["derived_warning_evidence"]
    ]


def test_successful_ping_troubleshooting_does_not_invent_failures(client):
    project_id, etag, pc_a, pc_b = _prepare_network(client, second_address="192.168.10.20")
    ping = _run_ping(client, project_id, etag, pc_a, pc_b)
    assert ping["aggregate_outcome"] == "SUCCESS"

    response = client.post(
        "/api/v1/ai-requests",
        json=_ai_payload(
            task_type="TROUBLESHOOTING",
            context_scope="SIMULATION",
            project_id=project_id,
            test_id=ping["test_id"],
        ),
    )
    assert response.status_code == 200
    body = response.json()["data"]
    assert body["status"] == "OK"
    assert body["grounding"]["aggregate_outcome"] == "SUCCESS"
    assert body["grounding"]["diagnostic_codes"] == []
    assert body["troubleshooting_steps"] == []


def test_stale_evidence_is_reported_after_a_later_mutation(client):
    project_id, etag, pc_a, pc_b = _prepare_network(client, second_address="192.168.10.20")
    ping = _run_ping(client, project_id, etag, pc_a, pc_b)

    r = client.post(
        f"/api/v1/projects/{project_id}/devices",
        json={"kind": "PC", "display_name": "PC-C"},
        headers={"If-Match": etag},
    )
    assert r.status_code == 201
    assert (
        r.json()["data"]["project"]["simulation_revision"]
        > ping["snapshot_ref"]["base_simulation_revision"]
    )

    response = client.post(
        "/api/v1/ai-requests",
        json=_ai_payload(
            task_type="TROUBLESHOOTING",
            context_scope="SIMULATION",
            project_id=project_id,
            test_id=ping["test_id"],
        ),
    )
    assert response.status_code == 200
    body = response.json()["data"]
    assert body["grounding"]["evidence_freshness"] == "STALE"
    assert body["grounding"]["aggregate_outcome"] == "SUCCESS"
    assert "simulation revision" in (body["notice"] or "")


def test_practice_generation_uses_current_project_context(client):
    project_id, _etag, _pc_a, _pc_b = _prepare_network(client, second_address="192.168.10.20")
    response = client.post(
        "/api/v1/ai-requests",
        json=_ai_payload(
            task_type="PRACTICE_GENERATION",
            context_scope="PROJECT",
            project_id=project_id,
            question="Give me practice questions about this topology.",
        ),
    )
    assert response.status_code == 200
    body = response.json()["data"]
    assert body["status"] == "OK"
    assert body["grounding"]["context_scope"] == "PROJECT"
    assert body["grounding"]["evidence_freshness"] == "CURRENT"
    assert body["practice_questions"]
    assert len(body["practice_questions"]) <= 10


def test_general_concept_explanation_does_not_require_a_project(client):
    response = client.post(
        "/api/v1/ai-requests",
        json=_ai_payload(
            task_type="CONCEPT_EXPLANATION",
            context_scope="GENERAL",
            question="What is ARP?",
        ),
    )
    assert response.status_code == 200
    assert "ETag" not in response.headers
    body = response.json()["data"]
    assert body["status"] == "REFUSED"
    assert body["refusal_reason"] == "MODEL_NOT_SELECTED"
    assert body["grounding"]["project_id"] is None
    assert body["grounding"]["project_state_revision"] is None
    assert body["grounding"]["project_simulation_revision"] is None
    assert body["grounding"]["evidence_freshness"] == "NOT_APPLICABLE"
    assert body["grounding"]["diagnostic_codes"] == []
    assert body["runtime"]["external_api"] is False


def test_unknown_test_id_returns_not_found(client):
    project_id, _etag, _pc_a, _pc_b = _prepare_network(client, second_address="192.168.10.20")
    response = client.post(
        "/api/v1/ai-requests",
        json=_ai_payload(
            task_type="TROUBLESHOOTING",
            context_scope="SIMULATION",
            project_id=project_id,
            test_id=str(uuid7()),
        ),
    )
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "NOT_FOUND"


def test_unknown_project_returns_not_found(client):
    response = client.post(
        "/api/v1/ai-requests",
        json=_ai_payload(
            task_type="PRACTICE_GENERATION",
            context_scope="PROJECT",
            project_id=str(uuid7()),
            question="Give me practice questions.",
        ),
    )
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "NOT_FOUND"


def test_ping_result_from_another_project_is_not_exposed(client):
    first_id, first_etag, pc_a, pc_b = _prepare_network(client, second_address="192.168.10.20")
    ping = _run_ping(client, first_id, first_etag, pc_a, pc_b)

    r = client.post("/api/v1/projects", json={"name": "Other Project"})
    other_id = r.json()["data"]["project"]["project_id"]
    response = client.post(
        "/api/v1/ai-requests",
        json=_ai_payload(
            task_type="TROUBLESHOOTING",
            context_scope="SIMULATION",
            project_id=other_id,
            test_id=ping["test_id"],
        ),
    )
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "NOT_FOUND"


def test_ai_request_does_not_require_if_match_or_mutate_project(client):
    project_id, _etag, _pc_a, _pc_b = _prepare_network(client, second_address="192.168.10.20")
    before = client.get(f"/api/v1/projects/{project_id}")
    before_etag = before.headers["ETag"]

    response = client.post(
        "/api/v1/ai-requests",
        json=_ai_payload(
            task_type="PRACTICE_GENERATION",
            context_scope="PROJECT",
            project_id=project_id,
            question="Give me practice questions.",
        ),
    )
    assert response.status_code == 200
    assert response.headers["ETag"] == before_etag

    after = client.get(f"/api/v1/projects/{project_id}")
    assert after.headers["ETag"] == before_etag
    assert after.json()["data"] == before.json()["data"]


def test_invalid_task_scope_pairing_is_rejected(client):
    response = client.post(
        "/api/v1/ai-requests",
        json=_ai_payload(
            task_type="TROUBLESHOOTING",
            context_scope="GENERAL",
        ),
    )
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"


def test_general_scope_rejects_project_id(client):
    response = client.post(
        "/api/v1/ai-requests",
        json=_ai_payload(
            task_type="CONCEPT_EXPLANATION",
            context_scope="GENERAL",
            project_id=str(uuid7()),
        ),
    )
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"


def test_project_scope_requires_project_id(client):
    response = client.post(
        "/api/v1/ai-requests",
        json=_ai_payload(
            task_type="PRACTICE_GENERATION",
            context_scope="PROJECT",
        ),
    )
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"


def test_simulation_scope_requires_project_and_test_id(client):
    missing_project = client.post(
        "/api/v1/ai-requests",
        json=_ai_payload(
            task_type="TROUBLESHOOTING",
            context_scope="SIMULATION",
            test_id=str(uuid7()),
        ),
    )
    assert missing_project.status_code == 422
    assert missing_project.json()["error"]["code"] == "VALIDATION_ERROR"

    missing_test = client.post(
        "/api/v1/ai-requests",
        json=_ai_payload(
            task_type="TROUBLESHOOTING",
            context_scope="SIMULATION",
            project_id=str(uuid7()),
        ),
    )
    assert missing_test.status_code == 422
    assert missing_test.json()["error"]["code"] == "VALIDATION_ERROR"


def test_conversation_is_bounded_and_structured(client):
    nine_turns = [
        {"role": "user" if index % 2 == 0 else "assistant", "content": f"turn {index}"}
        for index in range(9)
    ]
    too_many = client.post(
        "/api/v1/ai-requests",
        json=_ai_payload(
            task_type="CONCEPT_EXPLANATION",
            context_scope="GENERAL",
            conversation=nine_turns,
        ),
    )
    assert too_many.status_code == 422

    wrong_order = client.post(
        "/api/v1/ai-requests",
        json=_ai_payload(
            task_type="CONCEPT_EXPLANATION",
            context_scope="GENERAL",
            conversation=[{"role": "assistant", "content": "hello"}],
        ),
    )
    assert wrong_order.status_code == 422

    valid = client.post(
        "/api/v1/ai-requests",
        json=_ai_payload(
            task_type="CONCEPT_EXPLANATION",
            context_scope="GENERAL",
            conversation=[
                {"role": "user" if index % 2 == 0 else "assistant", "content": f"turn {index}"}
                for index in range(6)
            ],
        ),
    )
    assert valid.status_code == 200
    assert valid.json()["data"]["status"] == "REFUSED"


def test_simulation_context_uses_frozen_labels_after_rename_and_device_add(client, clean_engine):
    project_id, etag, pc_a, pc_b = _prepare_network(client, second_address="192.168.20.20")
    ping = _run_ping(client, project_id, etag, pc_a, pc_b)
    assert ping["aggregate_outcome"] == "FAILURE"

    current = client.get(f"/api/v1/projects/{project_id}")
    etag = current.headers["ETag"]
    renamed = client.patch(
        f"/api/v1/projects/{project_id}/devices/{pc_a}/name",
        json={"display_name": "RENAMED-PC-A"},
        headers={"If-Match": etag},
    )
    assert renamed.status_code == 200
    etag = renamed.headers["ETag"]

    added = client.post(
        f"/api/v1/projects/{project_id}/devices",
        json={"kind": "PC", "display_name": "PC-C"},
        headers={"If-Match": etag},
    )
    assert added.status_code == 201
    pc_c = added.json()["data"]["devices"][-1]["device_id"]

    response = client.post(
        "/api/v1/ai-requests",
        json=_ai_payload(
            task_type="TROUBLESHOOTING",
            context_scope="SIMULATION",
            project_id=project_id,
            test_id=ping["test_id"],
        ),
    )
    assert response.status_code == 200
    body = response.json()["data"]
    assert body["grounding"]["evidence_freshness"] == "STALE"

    # Frozen labels come from snapshot presentation metadata (captured names)
    # or, for legacy snapshots, frozen kind+sequence.  The later rename and the
    # added device never leak into the historical evidence.
    explanation = body["explanation"] or ""
    assert "RENAMED-PC-A" not in explanation
    assert "PC-C" not in explanation
    assert "PC-A" in explanation

    # Directly prove the context boundary: only snapshot devices and labels are present.
    factory = create_session_factory(clean_engine)
    with factory() as session:
        request = AIRequest(
            request_id=str(uuid7()),
            task_type=AITaskType.TROUBLESHOOTING,
            context_scope=AIContextScope.SIMULATION,
            question="Why did the ping fail?",
            project_id=project_id,
            test_id=ping["test_id"],
        )
        context = build_context(session, request)
    assert context.simulation is not None
    assert context.simulation.device_labels[pc_a] == "PC-A"
    assert context.simulation.device_labels[pc_b] == "PC-B"
    assert pc_c not in context.simulation.device_labels
    assert set(context.simulation.device_labels) == {pc_a, pc_b}
    assert "RENAMED-PC-A" not in context.simulation.device_labels.values()
    configuration_devices = context.simulation.configuration["devices"]
    assert {device["device_id"] for device in configuration_devices} == {pc_a, pc_b}


def test_historical_presentation_names_resolve_after_rename(client, clean_engine):
    project_id, etag, pc_a, pc_b = _prepare_network(client, second_address="192.168.20.20")

    renamed_before = client.patch(
        f"/api/v1/projects/{project_id}/devices/{pc_a}/name",
        json={"display_name": "Main-Office-PC"},
        headers={"If-Match": etag},
    )
    assert renamed_before.status_code == 200
    etag = renamed_before.headers["ETag"]
    ping = _run_ping(client, project_id, etag, pc_a, pc_b)
    assert ping["aggregate_outcome"] == "FAILURE"

    renamed_after = client.patch(
        f"/api/v1/projects/{project_id}/devices/{pc_a}/name",
        json={"display_name": "Later-Name"},
        headers={"If-Match": etag},
    )
    assert renamed_after.status_code == 200
    etag = renamed_after.headers["ETag"]
    added = client.post(
        f"/api/v1/projects/{project_id}/devices",
        json={"kind": "PC", "display_name": "PC-C"},
        headers={"If-Match": etag},
    )
    assert added.status_code == 201

    response = client.post(
        "/api/v1/ai-requests",
        json=_ai_payload(
            task_type="TROUBLESHOOTING",
            context_scope="SIMULATION",
            project_id=project_id,
            test_id=ping["test_id"],
        ),
    )
    assert response.status_code == 200
    body = response.json()["data"]
    explanation = body["explanation"] or ""
    assert "Main-Office-PC" in explanation
    assert "Later-Name" not in explanation
    assert "PC-C" not in explanation

    factory = create_session_factory(clean_engine)
    with factory() as session:
        request = AIRequest(
            request_id=str(uuid7()),
            task_type=AITaskType.TROUBLESHOOTING,
            context_scope=AIContextScope.SIMULATION,
            question="Why did the ping fail?",
            project_id=project_id,
            test_id=ping["test_id"],
        )
        context = build_context(session, request)
    assert context.simulation is not None
    assert context.simulation.device_labels[pc_a] == "Main-Office-PC"
    assert pc_b in context.simulation.device_labels
    assert context.simulation.device_labels[pc_b] != "Later-Name"


def test_project_freshness_after_save_uses_latest_topology(client, clean_engine):
    project_id, etag, pc_a, _pc_b = _prepare_network(client, second_address="192.168.10.20")

    # V1 -> V2: rename the first device and add a second PC, both saved.
    current = client.get(f"/api/v1/projects/{project_id}")
    assert current.status_code == 200
    etag = current.headers["ETag"]
    renamed = client.patch(
        f"/api/v1/projects/{project_id}/devices/{pc_a}/name",
        json={"display_name": "V2-PC-A"},
        headers={"If-Match": etag},
    )
    assert renamed.status_code == 200
    etag = renamed.headers["ETag"]
    added = client.post(
        f"/api/v1/projects/{project_id}/devices",
        json={"kind": "PC", "display_name": "PC-C"},
        headers={"If-Match": etag},
    )
    assert added.status_code == 201
    etag = added.headers["ETag"]

    response = client.post(
        "/api/v1/ai-requests",
        json=_ai_payload(
            task_type="PRACTICE_GENERATION",
            context_scope="PROJECT",
            project_id=project_id,
            question="Give me practice questions about this topology.",
        ),
    )
    assert response.status_code == 200
    body = response.json()["data"]
    assert body["status"] == "OK"
    assert body["grounding"]["context_scope"] == "PROJECT"
    assert body["grounding"]["evidence_freshness"] == "CURRENT"

    gateway_questions = [
        question
        for question in body["practice_questions"]
        if "default gateway" in question["question"]
    ]
    assert len(gateway_questions) == 1
    assert gateway_questions[0]["question"] == "What default gateway is configured for V2-PC-A?"
    assert gateway_questions[0]["expected_answer"] == "V2-PC-A: not configured."

    factory = create_session_factory(clean_engine)
    with factory() as session:
        request = AIRequest(
            request_id=str(uuid7()),
            task_type=AITaskType.PRACTICE_GENERATION,
            context_scope=AIContextScope.PROJECT,
            question="Give me practice questions about this topology.",
            project_id=project_id,
        )
        context = build_context(session, request)
    assert context.scope is AIContextScope.PROJECT
    assert context.project is not None
    assert any(device.display_name == "V2-PC-A" for device in context.project.devices)
    assert not any(device.display_name == "PC-A" for device in context.project.devices)


def test_new_ping_after_topology_update_uses_updated_snapshot(client):
    project_id, etag, pc_a, pc_b = _prepare_network(client, second_address="192.168.20.20")
    first_ping = _run_ping(client, project_id, etag, pc_a, pc_b)
    assert first_ping["aggregate_outcome"] == "FAILURE"

    # V2: rename + add a device, then successfully persist.
    current = client.get(f"/api/v1/projects/{project_id}")
    assert current.status_code == 200
    etag = current.headers["ETag"]
    renamed = client.patch(
        f"/api/v1/projects/{project_id}/devices/{pc_a}/name",
        json={"display_name": "V2-PC-A"},
        headers={"If-Match": etag},
    )
    assert renamed.status_code == 200
    etag = renamed.headers["ETag"]
    added = client.post(
        f"/api/v1/projects/{project_id}/devices",
        json={"kind": "PC", "display_name": "PC-C"},
        headers={"If-Match": etag},
    )
    assert added.status_code == 201
    etag = added.headers["ETag"]

    second_ping = _run_ping(client, project_id, etag, pc_a, pc_b)
    assert second_ping["aggregate_outcome"] == "FAILURE"
    assert (
        second_ping["snapshot_ref"]["base_simulation_revision"]
        > first_ping["snapshot_ref"]["base_simulation_revision"]
    )

    response = client.post(
        "/api/v1/ai-requests",
        json=_ai_payload(
            task_type="TROUBLESHOOTING",
            context_scope="SIMULATION",
            project_id=project_id,
            test_id=second_ping["test_id"],
        ),
    )
    assert response.status_code == 200
    body = response.json()["data"]
    assert body["grounding"]["test_id"] == second_ping["test_id"]
    assert body["grounding"]["snapshot_id"] == second_ping["snapshot_ref"]["snapshot_id"]
    assert body["grounding"]["evidence_freshness"] == "CURRENT"


def test_historical_ping_after_topology_update_keeps_original_snapshot(client):
    project_id, etag, pc_a, pc_b = _prepare_network(client, second_address="192.168.20.20")
    first_ping = _run_ping(client, project_id, etag, pc_a, pc_b)
    assert first_ping["aggregate_outcome"] == "FAILURE"

    current = client.get(f"/api/v1/projects/{project_id}")
    assert current.status_code == 200
    etag = current.headers["ETag"]
    renamed = client.patch(
        f"/api/v1/projects/{project_id}/devices/{pc_a}/name",
        json={"display_name": "V2-PC-A"},
        headers={"If-Match": etag},
    )
    assert renamed.status_code == 200
    etag = renamed.headers["ETag"]
    added = client.post(
        f"/api/v1/projects/{project_id}/devices",
        json={"kind": "PC", "display_name": "PC-C"},
        headers={"If-Match": etag},
    )
    assert added.status_code == 201

    response = client.post(
        "/api/v1/ai-requests",
        json=_ai_payload(
            task_type="TROUBLESHOOTING",
            context_scope="SIMULATION",
            project_id=project_id,
            test_id=first_ping["test_id"],
        ),
    )
    assert response.status_code == 200
    body = response.json()["data"]
    assert body["grounding"]["test_id"] == first_ping["test_id"]
    assert body["grounding"]["snapshot_id"] == first_ping["snapshot_ref"]["snapshot_id"]
    assert body["grounding"]["evidence_freshness"] == "STALE"
    assert body["grounding"]["aggregate_outcome"] == first_ping["aggregate_outcome"]


def test_simulation_context_failure_modes_are_clear_without_substitution(client, clean_engine):
    project_id, etag, pc_a, pc_b = _prepare_network(client, second_address="192.168.10.20")
    ping = _run_ping(client, project_id, etag, pc_a, pc_b)

    missing = client.post(
        "/api/v1/ai-requests",
        json=_ai_payload(
            task_type="TROUBLESHOOTING",
            context_scope="SIMULATION",
            project_id=project_id,
            test_id=str(uuid7()),
        ),
    )
    assert missing.status_code == 404
    assert missing.json()["error"]["code"] == "NOT_FOUND"

    unauthorized = client.post(
        "/api/v1/ai-requests",
        json=_ai_payload(
            task_type="TROUBLESHOOTING",
            context_scope="SIMULATION",
            project_id=str(uuid7()),
            test_id=ping["test_id"],
        ),
    )
    assert unauthorized.status_code == 404
    assert unauthorized.json()["error"]["code"] == "NOT_FOUND"

    factory = create_session_factory(clean_engine)
    with factory() as session:
        snapshot = session.get(SnapshotRef, uuid.UUID(str(ping["snapshot_ref"]["snapshot_id"])))
        assert snapshot is not None
        # The retention service may relax immutability inside its purge transaction.
        session.execute(text("SET LOCAL syntra.purge_mode = 'on'"))
        snapshot.configuration_digest = "0" * 64
        session.flush()
        session.commit()

    invalid = client.post(
        "/api/v1/ai-requests",
        json=_ai_payload(
            task_type="TROUBLESHOOTING",
            context_scope="SIMULATION",
            project_id=project_id,
            test_id=ping["test_id"],
        ),
    )
    assert invalid.status_code == 500
    assert invalid.json()["error"]["code"] == "INTERNAL_ERROR"
