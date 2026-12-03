"""Response grounding and safety validation for TASK-08.

The Gateway, not the model, attaches revisions, outcomes and diagnostic codes.
Validation then checks those fields against the context and rejects a small,
documented set of contradictory or mutation-claiming phrases.  This is a
safety net for the contract layer, not a substitute for TASK-09 evaluation.
"""

from __future__ import annotations

import re

from app.modules.ai.contracts import (
    AIContext,
    AIContextScope,
    AIEvidenceFreshness,
    AIRequest,
    AIResponse,
    AIResponseStatus,
    ResponseGrounding,
)

_CONTRADICTION_PATTERNS = {
    "FAILURE": (
        re.compile(r"\bping (?:succeeded|was successful|is successful)\b", re.IGNORECASE),
        re.compile(
            r"\ball (?:four )?(?:echo )?requests? (?:succeeded|received replies)\b",
            re.IGNORECASE,
        ),
        re.compile(r"\b0\s*% packet loss\b", re.IGNORECASE),
    ),
    "PARTIAL_SUCCESS": (
        re.compile(
            r"\ball (?:four )?(?:echo )?requests? (?:succeeded|received replies)\b", re.IGNORECASE
        ),
        re.compile(r"\b0\s*% packet loss\b", re.IGNORECASE),
    ),
    "SUCCESS": (
        re.compile(r"\bping (?:failed|was unsuccessful|is unsuccessful)\b", re.IGNORECASE),
        re.compile(r"\bno (?:echo )?repl(?:y|ies) (?:were|was) received\b", re.IGNORECASE),
        re.compile(r"\b100\s*% packet loss\b", re.IGNORECASE),
    ),
}

_MUTATION_CLAIM_PATTERNS = (
    re.compile(
        r"\bI (?:have |had )?(?:added|created|deleted|removed|modified|changed|"
        r"configured|connected|disconnected|renamed)\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\bI (?:will|can|shall) (?:add|create|delete|remove|modify|change|configure|"
        r"connect|disconnect|rename)\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\bthe (?:ai|assistant) (?:has |had )?(?:added|created|deleted|removed|modified|"
        r"changed|configured|connected|disconnected|renamed)\b",
        re.IGNORECASE,
    ),
)


class AIResponseValidationError(RuntimeError):
    """The runtime output contradicts or exceeds the authoritative context."""


def build_grounding(context: AIContext) -> ResponseGrounding:
    """Derive provenance from context only; no runtime input is accepted."""
    if context.scope is AIContextScope.SIMULATION:
        simulation = context.simulation
        if simulation is None:
            raise AIResponseValidationError("simulation context is missing")
        return ResponseGrounding(
            context_scope=context.scope,
            project_id=context.project_id,
            project_state_revision=context.project_state_revision,
            project_simulation_revision=context.project_simulation_revision,
            test_id=simulation.test_id,
            snapshot_id=simulation.snapshot_id,
            result_base_simulation_revision=simulation.base_simulation_revision,
            evidence_freshness=simulation.freshness,
            aggregate_outcome=simulation.aggregate_outcome,
            diagnostic_codes=[item.code for item in simulation.primary_diagnostics],
            warning_codes=list(simulation.warning_codes),
        )
    return ResponseGrounding(
        context_scope=context.scope,
        project_id=context.project_id,
        project_state_revision=context.project_state_revision,
        project_simulation_revision=context.project_simulation_revision,
        evidence_freshness=(
            AIEvidenceFreshness.CURRENT
            if context.scope is AIContextScope.PROJECT
            else AIEvidenceFreshness.NOT_APPLICABLE
        ),
    )


def _response_text(response: AIResponse) -> str:
    parts = [response.answer]
    if response.explanation:
        parts.append(response.explanation)
    parts.extend(response.troubleshooting_steps)
    return "\n".join(parts)


def _validate_text(response: AIResponse, context: AIContext) -> None:
    text = _response_text(response)
    for pattern in _MUTATION_CLAIM_PATTERNS:
        if pattern.search(text):
            raise AIResponseValidationError("AI response claims a topology mutation")
    if context.scope is not AIContextScope.SIMULATION or context.simulation is None:
        return
    outcome = context.simulation.aggregate_outcome
    if outcome is None:
        return
    for pattern in _CONTRADICTION_PATTERNS.get(outcome, ()):
        if pattern.search(text):
            raise AIResponseValidationError(
                f"AI response contradicts authoritative outcome {outcome}"
            )


def _validate_grounding(response: AIResponse, context: AIContext) -> None:
    grounding = response.grounding
    if grounding.context_scope is not context.scope:
        raise AIResponseValidationError("grounding scope does not match context")
    if grounding.project_id != context.project_id:
        raise AIResponseValidationError("grounding project does not match context")
    if grounding.project_state_revision != context.project_state_revision:
        raise AIResponseValidationError("grounding state revision does not match context")
    if grounding.project_simulation_revision != context.project_simulation_revision:
        raise AIResponseValidationError("grounding simulation revision does not match context")

    if context.scope is AIContextScope.SIMULATION:
        simulation = context.simulation
        if simulation is None:
            raise AIResponseValidationError("simulation context is missing")
        expected = {
            "test_id": simulation.test_id,
            "snapshot_id": simulation.snapshot_id,
            "result_base_simulation_revision": simulation.base_simulation_revision,
            "evidence_freshness": simulation.freshness,
            "aggregate_outcome": simulation.aggregate_outcome,
            "diagnostic_codes": [item.code for item in simulation.primary_diagnostics],
            "warning_codes": list(simulation.warning_codes),
        }
        actual = {
            "test_id": grounding.test_id,
            "snapshot_id": grounding.snapshot_id,
            "result_base_simulation_revision": grounding.result_base_simulation_revision,
            "evidence_freshness": grounding.evidence_freshness,
            "aggregate_outcome": grounding.aggregate_outcome,
            "diagnostic_codes": grounding.diagnostic_codes,
            "warning_codes": grounding.warning_codes,
        }
        if actual != expected:
            raise AIResponseValidationError("grounding does not mirror authoritative evidence")
        return

    if any(
        value is not None
        for value in (
            grounding.test_id,
            grounding.snapshot_id,
            grounding.result_base_simulation_revision,
            grounding.aggregate_outcome,
        )
    ):
        raise AIResponseValidationError("non-simulation response carries simulation grounding")
    if grounding.diagnostic_codes or grounding.warning_codes:
        raise AIResponseValidationError("non-simulation response carries evidence codes")


def _validate_practice_refs(response: AIResponse, context: AIContext) -> None:
    if not response.practice_questions:
        return
    project = context.project
    if project is None:
        raise AIResponseValidationError("practice questions require project context")
    known_refs = {
        *(str(device.device_id) for device in project.devices),
        *(str(interface.interface_id) for interface in project.interfaces),
        *(str(connection.connection_id) for connection in project.connections),
        *(str(route.route_id) for route in project.static_routes),
    }
    for question in response.practice_questions:
        unknown = set(question.grounding_refs) - known_refs
        if unknown:
            raise AIResponseValidationError(
                "practice question references facts outside the project context"
            )


def validate_response(
    response: AIResponse,
    request: AIRequest,
    context: AIContext,
) -> None:
    """Reject a response that is structurally or factually inconsistent."""
    if response.request_id != request.request_id:
        raise AIResponseValidationError("response request_id does not match request")
    if response.task_type is not request.task_type:
        raise AIResponseValidationError("response task_type does not match request")
    if response.context_scope is not request.context_scope:
        raise AIResponseValidationError("response context_scope does not match request")
    if request.project_id != context.project_id:
        raise AIResponseValidationError("request project_id does not match context")
    if context.scope is AIContextScope.SIMULATION:
        simulation = context.simulation
        if simulation is None or request.test_id != simulation.test_id:
            raise AIResponseValidationError("request test_id does not match context")
    _validate_grounding(response, context)
    _validate_text(response, context)
    _validate_practice_refs(response, context)


def unavailable_response(
    request: AIRequest,
    context: AIContext,
    reason: str,
) -> AIResponse:
    """Build a safe FR-046 response without altering simulation truth."""
    return AIResponse(
        request_id=request.request_id,
        task_type=request.task_type,
        context_scope=request.context_scope,
        status=AIResponseStatus.UNAVAILABLE,
        answer=(
            "AI assistance is unavailable right now. The deterministic Simulation Engine "
            "result is unchanged and remains the authoritative outcome."
        ),
        grounding=build_grounding(context),
        runtime={"kind": "DETERMINISTIC_TEMPLATE", "model_id": None, "external_api": False},
        unavailable_reason=reason,
        notice="No simulation result or project configuration was modified.",
    )
