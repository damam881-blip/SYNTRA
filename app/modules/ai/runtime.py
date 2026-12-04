"""Replaceable inference-runtime boundary for TASK-08.

No model is selected here.  ``DeterministicTemplateRuntime`` is an honest
placeholder that demonstrates the contract, grounding and safety validation
using only facts already present in the context.  TASK-09 may add a selected
open-weight model/runtime behind the same ``InferenceRuntime`` protocol; it must
not add an external AI API.
"""

from __future__ import annotations

from typing import Protocol

from app.modules.ai.contracts import (
    AIContextScope,
    AIEvidenceFreshness,
    AIPracticeQuestion,
    AIResponseStatus,
    AITaskType,
    InstructionPacket,
    RuntimeOutput,
    SimulationDiagnosticContext,
    SimulationEvidenceContext,
)

MODEL_NOT_SELECTED = "MODEL_NOT_SELECTED"
INSUFFICIENT_PROJECT_CONTEXT = "INSUFFICIENT_PROJECT_CONTEXT"

_GUIDANCE: dict[str, str] = {
    "SOURCE_IPV4_UNCONFIGURED": (
        "confirm the source interface has an IPv4 address and prefix configured"
    ),
    "SOURCE_INTERFACE_DISABLED": (
        "check whether the source interface is administratively disabled"
    ),
    "SOURCE_LINK_DOWN": "verify the source interface has a valid connected link",
    "UNSUPPORTED_PING_ENDPOINT": "confirm that only PC and Server devices are Ping endpoints",
    "DUPLICATE_IP_ENDPOINT_CONFLICT": ("check for duplicate IPv4 addresses in the same L2 domain"),
    "MISSING_DEFAULT_GATEWAY": "check the host default gateway for an off-link destination",
    "OFF_LINK_DEFAULT_GATEWAY": (
        "check that the default gateway belongs to a directly connected subnet"
    ),
    "SELF_REFERENCING_GATEWAY": "check that the host gateway is not the host's own address",
    "NO_MATCHING_ROUTE": "check for a route matching the destination network",
    "NO_ELIGIBLE_ROUTE": "check that a matching route's interface is operational and eligible",
    "STATIC_NEXT_HOP_INELIGIBLE": (
        "check that the static next hop is reachable through an active connected network"
    ),
    "NON_FORWARDING_GATEWAY": "check that the gateway is a forwarding router with a usable path",
    "ARP_NO_RESPONSE": (
        "check L2 connectivity and whether the target IPv4 address is configured "
        "on a reachable interface"
    ),
    "ARP_AMBIGUOUS_RESPONSE": "check for duplicate IPv4 addresses in the same L2 domain",
    "ARP_SAFETY_LIMITED": "review the L2 topology for loops or excessive flooding",
    "ARP_RESOLUTION_DEADLINE": "check that ARP replies return before the resolution deadline",
    "TTL_EXPIRED": "check the routed path length and whether a routing loop exists",
    "ICMP_ERROR_SUPPRESSED": "note that the ICMP error was suppressed; it is secondary evidence",
    "ICMP_ERROR_DELIVERY_FAILED": ("check whether the ICMP error could be delivered to the source"),
    "ECHO_REQUEST_DROPPED": "check the recorded drop location for the forward request",
    "ECHO_REPLY_DROPPED": "check the recorded drop location for the return reply",
    "ECHO_REPLY_MISMATCH": (
        "check ICMP identifier and sequence matching; an unrelated reply cannot satisfy the request"
    ),
    "ECHO_REPLY_DUPLICATE": "check for duplicate replies; only one matching reply counts",
    "ECHO_REPLY_LATE": "check whether the reply arrived after the recorded deadline",
    "ECHO_TIMEOUT": "check the forward and return paths against the recorded deadline",
    "FRAME_BRANCH_TRAVERSAL_LIMIT": (
        "review the L2 topology because a flooding branch limit was reached"
    ),
    "REQUEST_EVENT_BUDGET_EXHAUSTED": "review the request for excessive generated events",
    "TEST_EVENT_BUDGET_EXHAUSTED": "review the test for excessive generated events",
    "MAC_FLAPPING_DETECTED": "check for a changing L2 topology or a switching loop",
    "L2_LOOP_OBSERVED": "check for an L2 loop; loops are diagnostic and safety-constrained",
    "OBSERVATION_TRUNCATED": (
        "note that late evidence was truncated; finalized outcomes are unchanged"
    ),
    "PENDING_EVENTS_CANCELLED": ("note that pending events were cancelled when the test finalized"),
    "RETURN_PATH_FAILURE": "check the return path from the destination back to the source",
    "CONFIGURATION_WARNING_OBSERVED": (
        "review the derived configuration warnings recorded with the test"
    ),
}


class RuntimeUnavailableError(RuntimeError):
    """Raised when the configured runtime cannot produce a response."""


class RuntimeTimeoutError(RuntimeError):
    """Raised when a runtime's configured inference deadline expires.

    Concrete TASK-09 adapters must enforce and, where supported, cancel their
    own work at the deadline before raising this signal.
    """


class InferenceRuntime(Protocol):
    """Minimal protocol every TASK-09 runtime must satisfy."""

    def generate(self, packet: InstructionPacket) -> RuntimeOutput: ...


def _device_label(simulation: SimulationEvidenceContext, device_id) -> str:
    if device_id is None:
        return "an unspecified device"
    key = str(device_id)
    return simulation.device_labels.get(key, key)


def _diagnostic_phrase(
    simulation: SimulationEvidenceContext, diagnostic: SimulationDiagnosticContext
) -> str:
    device = _device_label(simulation, diagnostic.detected_device_id)
    direction = diagnostic.direction.lower()
    return f"{diagnostic.code} on the {direction} path at {device}"


def _notices(simulation: SimulationEvidenceContext) -> str | None:
    parts: list[str] = []
    if simulation.freshness is AIEvidenceFreshness.STALE:
        parts.append(
            "This evidence refers to simulation revision "
            f"{simulation.base_simulation_revision}; the project is now at revision "
            f"{simulation.current_simulation_revision}."
        )
    if simulation.observation_status == "TRUNCATED":
        parts.append("Late observation evidence was truncated; finalized outcomes are unchanged.")
    if simulation.execution_status == "INCOMPLETE":
        parts.append("The simulation is INCOMPLETE; no later request outcomes were inferred.")
    return " ".join(parts) or None


def _summary(simulation: SimulationEvidenceContext) -> str:
    statistics = simulation.statistics
    if simulation.execution_status == "INCOMPLETE":
        return (
            "The deterministic Simulation Engine recorded an INCOMPLETE execution. "
            "No aggregate outcome was finalized."
        )
    if simulation.aggregate_outcome == "SUCCESS":
        return (
            "The deterministic Simulation Engine recorded SUCCESS: "
            f"{statistics.replies_received} of {statistics.requests_sent} "
            "Echo Requests received matching replies."
        )
    if simulation.aggregate_outcome == "PARTIAL_SUCCESS":
        return (
            "The deterministic Simulation Engine recorded PARTIAL_SUCCESS: "
            f"{statistics.replies_received} of {statistics.requests_sent} "
            "Echo Requests received matching replies."
        )
    if statistics.requests_sent == 0:
        return (
            "The deterministic Simulation Engine recorded FAILURE before any Echo Request "
            "was emitted, so no packet-loss percentage is reported."
        )
    return (
        "The deterministic Simulation Engine recorded FAILURE: "
        f"{statistics.replies_received} of {statistics.requests_sent} "
        "Echo Requests received matching replies."
    )


def _explanation(simulation: SimulationEvidenceContext) -> str:
    parts = [_summary(simulation)]
    if simulation.primary_diagnostics:
        described = ", ".join(
            _diagnostic_phrase(simulation, diagnostic)
            for diagnostic in simulation.primary_diagnostics
        )
        parts.append(f"Recorded primary diagnostics: {described}.")
    else:
        parts.append("No primary failure diagnostic was recorded for this test.")
    if (
        simulation.aggregate_outcome == "SUCCESS"
        and simulation.statistics.rtt_avg_ns_rounded is not None
    ):
        parts.append(
            "The average RTT across successful replies was "
            f"{simulation.statistics.rtt_avg_ns_rounded} ns."
        )
    if simulation.warning_codes:
        parts.append(
            "Recorded configuration warnings: " + ", ".join(simulation.warning_codes) + "."
        )
    return " ".join(parts)


def _troubleshooting_steps(simulation: SimulationEvidenceContext) -> list[str]:
    if simulation.aggregate_outcome not in {"FAILURE", "PARTIAL_SUCCESS"}:
        return []
    steps: list[str] = []
    seen: set[str] = set()
    for diagnostic in simulation.primary_diagnostics:
        if diagnostic.code in seen:
            continue
        seen.add(diagnostic.code)
        guidance = _GUIDANCE.get(
            diagnostic.code,
            "review the recorded diagnostic and the affected device or interface",
        )
        steps.append(f"Recorded {diagnostic.code}: {guidance}.")
        if len(steps) == 10:
            break
    if not steps:
        steps.append(
            "Review the recorded result and evidence: no primary diagnostic guidance "
            "is available for this case."
        )
    return steps


def _practice_questions(packet: InstructionPacket) -> RuntimeOutput:
    project = packet.context.project
    if project is None or not project.devices:
        return RuntimeOutput(
            status=AIResponseStatus.REFUSED,
            answer=(
                "Practice questions require at least one device in the current project. "
                "Add a device and try again."
            ),
            refusal_reason=INSUFFICIENT_PROJECT_CONTEXT,
        )

    kind_counts: dict[str, int] = {}
    for device in project.devices:
        kind_counts[device.kind] = kind_counts.get(device.kind, 0) + 1
    kinds = ", ".join(f"{count} {kind}" for kind, count in sorted(kind_counts.items()))
    questions = [
        AIPracticeQuestion(
            question="How many devices are in the current topology, by kind?",
            expected_answer=f"{len(project.devices)} devices: {kinds}.",
            grounding_refs=[str(project.devices[0].device_id)],
        )
    ]

    disabled = [
        interface for interface in project.interfaces if interface.admin_state == "DISABLED"
    ]
    labels = {str(device.device_id): device.display_name for device in project.devices}
    if disabled:
        answer = ", ".join(
            f"{interface.display_name} on "
            f"{labels.get(str(interface.device_id), str(interface.device_id))}"
            for interface in disabled
        )
    else:
        answer = "No interfaces are administratively disabled."
    questions.append(
        AIPracticeQuestion(
            question="Which interfaces, if any, are administratively disabled?",
            expected_answer=answer,
            grounding_refs=[str(interface.interface_id) for interface in disabled[:10]],
        )
    )

    questions.append(
        AIPracticeQuestion(
            question="How many static routes are configured in this project?",
            expected_answer=f"{len(project.static_routes)} static route(s).",
            grounding_refs=[str(route.route_id) for route in project.static_routes[:10]],
        )
    )

    hosts = [device for device in project.devices if device.kind in {"PC", "SERVER"}]
    if hosts:
        host = hosts[0]
        gateway = host.default_gateway_ipv4 or "not configured"
        questions.append(
            AIPracticeQuestion(
                question=f"What default gateway is configured for {host.display_name}?",
                expected_answer=f"{host.display_name}: {gateway}.",
                grounding_refs=[str(host.device_id)],
            )
        )

    return RuntimeOutput(
        status=AIResponseStatus.OK,
        answer=(
            f"Generated {len(questions)} practice questions grounded in the current "
            f"project revision {project.state_revision}."
        ),
        practice_questions=questions,
        notice="Deterministic TASK-08 template; the TASK-09 model/runtime is not selected yet.",
    )


class DeterministicTemplateRuntime:
    """Grounded, deterministic placeholder for the TASK-09 model runtime."""

    def generate(self, packet: InstructionPacket) -> RuntimeOutput:
        if packet.task_type is AITaskType.TROUBLESHOOTING:
            simulation = packet.context.simulation
            if simulation is None:
                raise RuntimeUnavailableError("simulation context is missing")
            return RuntimeOutput(
                status=AIResponseStatus.OK,
                answer=_summary(simulation),
                explanation=_explanation(simulation),
                troubleshooting_steps=_troubleshooting_steps(simulation),
                notice=_notices(simulation),
            )

        if packet.task_type is AITaskType.PRACTICE_GENERATION:
            return _practice_questions(packet)

        if packet.context.scope is AIContextScope.SIMULATION:
            answer = (
                "Free-form chat is not available in this TASK-08 build because the local "
                "model has not been selected yet. For the recorded Ping result, submit a "
                "TROUBLESHOOTING request; the deterministic troubleshooting path explains "
                "the authoritative evidence without inventing facts."
            )
        else:
            answer = (
                "This TASK-08 build provides the AI contract, read-only context pipeline "
                "and grounding validation, but no local language model has been selected "
                "yet. General tutoring and concept explanations require the TASK-09 "
                "model/runtime. No external AI API is used."
            )
        return RuntimeOutput(
            status=AIResponseStatus.REFUSED,
            answer=answer,
            refusal_reason=MODEL_NOT_SELECTED,
            notice="No external AI API is used; model selection belongs to TASK-09.",
        )
