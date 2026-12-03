"""Read-only AI context assembly for TASK-08.

Nothing in this module mutates project or simulation state.  Simulation
evidence is read from the immutable ``snapshot_ref`` captured with the Ping
result; current project configuration is read only for the PROJECT scopes.  The
two are never mixed for behavioural facts, which is what makes BR-008/NFR-005
auditable.
"""

from __future__ import annotations

import json
import uuid
from copy import deepcopy
from typing import Any

from sqlalchemy.orm import Session

from app.core.exceptions import InternalError, NotFoundError, ValidationError
from app.db.document import project_document
from app.db.models import SnapshotRef
from app.db.snapshot import verify_snapshot
from app.modules.ai.contracts import (
    AIContext,
    AIContextScope,
    AIEvidenceFreshness,
    AIRequest,
    ProjectConnectionContext,
    ProjectContext,
    ProjectDeviceContext,
    ProjectInterfaceContext,
    ProjectStaticRouteContext,
    SimulationDiagnosticContext,
    SimulationEvidenceContext,
    SimulationRequestContext,
    SimulationStatistics,
)
from app.modules.ai.intent import route_request
from app.modules.logs import service as logs_service

MAX_PROJECT_DEVICES = 30
MAX_PROJECT_INTERFACES = 180
MAX_PROJECT_CONNECTIONS = 50
MAX_PROJECT_STATIC_ROUTES = 200


def _uuid_or_none(value: str | None) -> uuid.UUID | None:
    return None if value is None else uuid.UUID(value)


def _project_context(document: dict[str, Any]) -> ProjectContext:
    devices = document["devices"]
    interfaces = document["interfaces"]
    connections = document["connections"]
    routes = document["static_routes"]
    if (
        len(devices) > MAX_PROJECT_DEVICES
        or len(interfaces) > MAX_PROJECT_INTERFACES
        or len(connections) > MAX_PROJECT_CONNECTIONS
        or len(routes) > MAX_PROJECT_STATIC_ROUTES
    ):
        raise ValidationError("project exceeds the TASK-08 AI context limits")

    return ProjectContext(
        state_revision=document["project"]["state_revision"],
        simulation_revision=document["project"]["simulation_revision"],
        devices=[
            ProjectDeviceContext(
                device_id=device["device_id"],
                kind=device["kind"],
                display_name=device["display_name"],
                default_gateway_ipv4=device.get("default_gateway_ipv4"),
            )
            for device in devices
        ],
        interfaces=[
            ProjectInterfaceContext(
                interface_id=interface["interface_id"],
                device_id=interface["device_id"],
                display_name=interface["display_name"],
                admin_state=interface["admin_state"],
                ipv4_address=(interface.get("ipv4") or {}).get("address"),
                ipv4_prefix_length=(interface.get("ipv4") or {}).get("prefix_length"),
            )
            for interface in interfaces
        ],
        connections=[
            ProjectConnectionContext(
                connection_id=connection["connection_id"],
                interface_a_id=connection["interface_a_id"],
                interface_b_id=connection["interface_b_id"],
                cable_type=connection["cable_type"],
            )
            for connection in connections
        ],
        static_routes=[
            ProjectStaticRouteContext(
                route_id=route["route_id"],
                router_device_id=route["router_device_id"],
                destination_network=route["destination_network"],
                prefix_length=route["prefix_length"],
                next_hop_ipv4=route["next_hop_ipv4"],
            )
            for route in routes
        ],
    )


def _frozen_device_labels(
    devices: list[dict[str, Any]],
    presentation_devices: dict[str, Any] | None,
) -> dict[str, str]:
    """Derive stable historical labels for one frozen snapshot.

    Presentation metadata captured at snapshot time wins (it holds the
    user-visible display names of that exact moment).  When the metadata is
    absent (legacy snapshots) a stable generated label from the frozen
    ``kind``/``device_sequence`` is used instead.  Current project display names
    are never consulted, so a later rename or a newly added device cannot leak
    into historical evidence.
    """
    labels: dict[str, str] = {}
    for device in devices:
        key = str(device["device_id"])
        entry = (presentation_devices or {}).get(key) or {}
        labels[key] = entry.get("display_name") or f"{device['kind']}-{device['device_sequence']}"
    return labels


def _simulation_context(
    session: Session,
    project_id: uuid.UUID,
    test_id: uuid.UUID,
    document: dict[str, Any],
) -> SimulationEvidenceContext:
    try:
        row = logs_service.get_ping_result(session, test_id)
    except (ValueError, LookupError) as exc:
        raise NotFoundError(f"Ping result {test_id} does not exist") from exc
    if row.project_id != project_id:
        raise NotFoundError(f"Ping result {test_id} does not exist in project {project_id}")

    snapshot = session.get(SnapshotRef, row.snapshot_id)
    if snapshot is None:
        raise InternalError(f"snapshot {row.snapshot_id} referenced by the Ping result is missing")
    try:
        verify_snapshot(snapshot)
    except ValueError as exc:
        raise InternalError(str(exc)) from exc

    result = json.loads(row.canonical_json)
    if result.get("project_id") != str(project_id) or result.get("test_id") != str(test_id):
        raise InternalError("stored Ping result identity does not match the requested context")

    snapshot_ref = result["snapshot_ref"]
    if snapshot_ref.get("snapshot_id") != str(snapshot.snapshot_id):
        raise InternalError("stored Ping result snapshot reference is inconsistent")

    # Labels and topology must come from the same frozen document that produced
    # the Ping result. Reading display names from the current project would let a
    # later rename or a newly added device leak into historical evidence.
    try:
        snapshot_document = json.loads(snapshot.canonical_json)
        snapshot_devices = snapshot_document["devices"]
    except (ValueError, KeyError, TypeError) as exc:
        raise InternalError("stored snapshot canonical configuration is invalid") from exc

    current_simulation_revision = document["project"]["simulation_revision"]
    freshness = (
        AIEvidenceFreshness.CURRENT
        if snapshot.base_simulation_revision == current_simulation_revision
        else AIEvidenceFreshness.STALE
    )

    statistics = SimulationStatistics(**result["statistics"])
    requests = [
        SimulationRequestContext(
            sequence=item["sequence"],
            outcome=item["outcome"],
            forward_path_status=item["forward_path_status"],
            return_path_status=item["return_path_status"],
            rtt_ns=item.get("rtt_ns"),
            primary_diagnostic_id=item.get("primary_diagnostic_id"),
        )
        for item in result["request_results"]
    ]

    diagnostics = [
        SimulationDiagnosticContext(
            diagnostic_id=item["diagnostic_id"],
            code=item["code"],
            classification=item["classification"],
            direction=item["direction"],
            request_sequence=item.get("request_sequence"),
            detected_device_id=_uuid_or_none(item.get("detected_device_id")),
            detected_interface_id=_uuid_or_none(item.get("detected_interface_id")),
            evidence_completeness=item["evidence_completeness"],
        )
        for item in result["diagnostics"]
        if item.get("is_primary") is True
    ]

    warning_codes = list(
        dict.fromkeys(warning["code"] for warning in result.get("derived_warning_evidence", []))
    )
    device_labels = _frozen_device_labels(
        snapshot_devices, (snapshot.presentation_json or {}).get("devices")
    )

    return SimulationEvidenceContext(
        test_id=test_id,
        source_device_id=row.source_device_id,
        destination_device_id=row.destination_device_id,
        snapshot_id=snapshot.snapshot_id,
        base_state_revision=snapshot.base_state_revision,
        base_simulation_revision=snapshot.base_simulation_revision,
        current_state_revision=document["project"]["state_revision"],
        current_simulation_revision=current_simulation_revision,
        schema_version=snapshot.schema_version,
        configuration_digest=snapshot.configuration_digest,
        freshness=freshness,
        aggregate_outcome=result["aggregate_outcome"],
        execution_status=result["execution_status"],
        observation_status=result["observation_status"],
        statistics=statistics,
        requests=requests,
        primary_diagnostics=diagnostics,
        warning_codes=warning_codes,
        device_labels=device_labels,
        configuration=deepcopy(snapshot_document),
    )


def build_context(session: Session, request: AIRequest) -> AIContext:
    """Assemble the exact context a TASK-08 request is allowed to receive.

    GENERAL requests do not touch project or simulation state at all. PROJECT
    and SIMULATION requests require a project ID (enforced by the request
    contract) and read that project under one consistent transaction.

    The caller must end the read transaction before a slow TASK-09 inference
    call; the returned Pydantic model is fully detached from the database.
    """
    plan = route_request(request)

    if plan.context_scope is AIContextScope.GENERAL:
        return AIContext(
            scope=plan.context_scope,
            conversation=list(plan.selected_conversation),
        )

    project_id = request.project_id
    if project_id is None:
        raise ValueError(f"{plan.context_scope.value} requests require project_id")

    document = project_document(session, project_id)
    project_state_revision = document["project"]["state_revision"]
    project_simulation_revision = document["project"]["simulation_revision"]
    project_context = _project_context(document) if plan.needs_project_document else None
    simulation_context = (
        _simulation_context(session, project_id, request.test_id, document)
        if plan.needs_simulation_evidence and request.test_id is not None
        else None
    )

    return AIContext(
        project_id=project_id,
        project_state_revision=project_state_revision,
        project_simulation_revision=project_simulation_revision,
        scope=plan.context_scope,
        project=project_context,
        simulation=simulation_context,
        conversation=list(plan.selected_conversation),
    )
