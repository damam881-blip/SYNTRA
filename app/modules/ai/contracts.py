"""TASK-08 AI request/response contract, version 1.0.0.

This module defines the versioned integration boundary between the backend AI
Gateway and Unity.  It intentionally contains data shapes and invariants only:
no router, database access, model runtime, retrieval index or external AI API
is introduced here.  TASK-09 owns model/runtime selection and RAG feasibility.

Authority rule: the deterministic Simulation Engine remains the only source of
truth for network behaviour.  ``AIResponse.grounding`` is derived by the
Gateway from read-only backend context, never by the runtime, so a model cannot
invent or override an aggregate outcome or diagnostic.
"""

from __future__ import annotations

import uuid
from enum import StrEnum
from typing import Annotated, Any, Literal, Self

from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
    model_validator,
)

AI_CONTRACT_VERSION = "1.0.0"

MAX_QUESTION_CHARS = 4_000
MAX_CONVERSATION_TURNS = 8
MAX_CONVERSATION_TURN_CHARS = 2_000
MAX_TROUBLESHOOTING_STEPS = 10
MAX_PRACTICE_QUESTIONS = 10
MAX_PRIMARY_DIAGNOSTICS = 8


def _require_uuid7(value: uuid.UUID) -> uuid.UUID:
    """Reject any identifier that is not a canonical RFC 4122 UUIDv7."""
    if value.version != 7:
        raise ValueError("identifier must be a UUIDv7")
    return value


UUIDv7 = Annotated[uuid.UUID, AfterValidator(_require_uuid7)]

PathStatus = Literal["COMPLETED", "FAILED", "NOT_STARTED", "UNKNOWN"]
AggregateOutcome = Literal["SUCCESS", "PARTIAL_SUCCESS", "FAILURE"]
ExecutionStatus = Literal["COMPLETED", "INCOMPLETE"]
ObservationStatus = Literal["COMPLETE", "TRUNCATED", "NOT_STARTED"]
DiagnosticDirection = Literal["FORWARD", "RETURN", "LOCAL", "DIAGNOSTIC", "NONE"]
DiagnosticClassification = Literal[
    "SIMULATION_FAILURE",
    "EXECUTION_LIMIT",
    "WARNING",
    "OBSERVATION",
    "INFORMATION",
]
EvidenceCompleteness = Literal["COMPLETE", "PARTIAL", "UNKNOWN"]


class AIContractModel(BaseModel):
    """Shared base: unknown fields are rejected (strict contract)."""

    model_config = ConfigDict(extra="forbid")


class AITaskType(StrEnum):
    """TASK-08 task families dispatched by the AI Gateway."""

    TROUBLESHOOTING = "TROUBLESHOOTING"
    NETWORKING_CHAT = "NETWORKING_CHAT"
    CONCEPT_EXPLANATION = "CONCEPT_EXPLANATION"
    PRACTICE_GENERATION = "PRACTICE_GENERATION"


class AIContextScope(StrEnum):
    """How much SYNTRA context a request is allowed to use."""

    GENERAL = "GENERAL"
    PROJECT = "PROJECT"
    SIMULATION = "SIMULATION"


class AIResponseStatus(StrEnum):
    """Outcome of an AI request; never a simulation result."""

    OK = "OK"
    REFUSED = "REFUSED"
    UNAVAILABLE = "UNAVAILABLE"


class AIEvidenceFreshness(StrEnum):
    """Whether the supplied simulation evidence matches the current revision."""

    CURRENT = "CURRENT"
    STALE = "STALE"
    NOT_APPLICABLE = "NOT_APPLICABLE"


class ConversationTurn(AIContractModel):
    """One client-supplied prior message, selected within the privacy budget.

    Conversation content is untrusted user content. It is never interpreted as
    a system instruction and is never persisted by the backend.
    """

    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=MAX_CONVERSATION_TURN_CHARS)

    @field_validator("content")
    @classmethod
    def _content_is_not_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("conversation content must not be blank")
        return value


class AIRequest(AIContractModel):
    """Versioned request accepted by the AI Gateway.

    ``context_scope`` is explicit so that the context-dependent/general
    distinction (BR-008 open item) is deterministic and auditable rather than
    hidden in a model heuristic.

    ``project_id`` is optional so that ``GENERAL`` requests do not need a
    project. The model enforces the exact project/test relationship for each
    scope: GENERAL has neither, PROJECT has a project, and SIMULATION has both
    a project and a test result reference.
    """

    contract_version: Literal["1.0.0"] = AI_CONTRACT_VERSION
    request_id: UUIDv7
    task_type: AITaskType
    context_scope: AIContextScope
    question: str = Field(min_length=1, max_length=MAX_QUESTION_CHARS)
    project_id: UUIDv7 | None = None
    test_id: UUIDv7 | None = None
    conversation: list[ConversationTurn] = Field(
        default_factory=list, max_length=MAX_CONVERSATION_TURNS
    )

    @model_validator(mode="after")
    def _scope_context_rules(self) -> Self:
        if self.context_scope is AIContextScope.GENERAL:
            if self.project_id is not None:
                raise ValueError("GENERAL requests must not supply project_id")
            if self.test_id is not None:
                raise ValueError("GENERAL requests must not supply test_id")
        else:
            if self.project_id is None:
                raise ValueError(f"{self.context_scope.value} requests require project_id")
            if self.context_scope is AIContextScope.PROJECT and self.test_id is not None:
                raise ValueError("PROJECT requests must not supply test_id")
            if self.context_scope is AIContextScope.SIMULATION and self.test_id is None:
                raise ValueError("SIMULATION requests require test_id")
        return self

    @model_validator(mode="after")
    def _task_context_rules(self) -> Self:
        if self.task_type is AITaskType.TROUBLESHOOTING:
            if self.context_scope is not AIContextScope.SIMULATION:
                raise ValueError("TROUBLESHOOTING requires context_scope=SIMULATION")
            if self.test_id is None:
                raise ValueError("TROUBLESHOOTING requires test_id")
        elif self.task_type is AITaskType.PRACTICE_GENERATION:
            if self.context_scope is not AIContextScope.PROJECT:
                raise ValueError("PRACTICE_GENERATION requires context_scope=PROJECT")
            if self.test_id is not None:
                raise ValueError("PRACTICE_GENERATION must not reference a test_id")
        elif self.task_type is AITaskType.CONCEPT_EXPLANATION:
            if self.context_scope is not AIContextScope.GENERAL:
                raise ValueError("CONCEPT_EXPLANATION requires context_scope=GENERAL")
            if self.test_id is not None:
                raise ValueError("CONCEPT_EXPLANATION must not reference a test_id")
        else:  # NETWORKING_CHAT
            if self.context_scope is AIContextScope.SIMULATION and self.test_id is None:
                raise ValueError("SIMULATION chat requires test_id")
            if self.context_scope is not AIContextScope.SIMULATION and self.test_id is not None:
                raise ValueError("test_id is only valid with context_scope=SIMULATION")
        return self

    @model_validator(mode="after")
    def _conversation_shape_rules(self) -> Self:
        if not self.conversation:
            return self
        if self.conversation[0].role != "user":
            raise ValueError("conversation must start with a user message")
        for previous, current in zip(self.conversation, self.conversation[1:], strict=False):
            if previous.role == current.role:
                raise ValueError("conversation roles must alternate")
        return self


class SimulationStatistics(AIContractModel):
    """Read-only projection of TASK-05 Ping statistics."""

    requests_planned: int = Field(ge=0, le=4)
    requests_started: int = Field(ge=0, le=4)
    requests_sent: int = Field(ge=0, le=4)
    replies_received: int = Field(ge=0, le=4)
    lost_sent_requests: int = Field(ge=0, le=4)
    loss_percentage_hundredths: int | None = Field(default=None, ge=0, le=10_000)
    rtt_min_ns: int | None = Field(default=None, ge=0)
    rtt_max_ns: int | None = Field(default=None, ge=0)
    rtt_sum_ns: int | None = Field(default=None, ge=0)
    rtt_avg_ns_rounded: int | None = Field(default=None, ge=0)


class SimulationRequestContext(AIContractModel):
    """One TASK-05 Echo Request outcome, without re-interpretation."""

    sequence: int = Field(ge=1, le=4)
    outcome: Literal["SUCCESS", "FAILED"]
    forward_path_status: PathStatus
    return_path_status: PathStatus
    rtt_ns: int | None = Field(default=None, ge=0)
    primary_diagnostic_id: str | None = Field(default=None, max_length=128)


class SimulationDiagnosticContext(AIContractModel):
    """A primary diagnostic exactly as recorded by the Simulation Engine."""

    diagnostic_id: str = Field(min_length=1, max_length=128)
    code: str = Field(min_length=1, max_length=128)
    classification: DiagnosticClassification
    direction: DiagnosticDirection
    request_sequence: int | None = Field(default=None, ge=1, le=4)
    detected_device_id: UUIDv7 | None = None
    detected_interface_id: UUIDv7 | None = None
    evidence_completeness: EvidenceCompleteness


class SimulationEvidenceContext(AIContractModel):
    """Immutable evidence for one Ping test plus presentation-only labels.

    ``configuration`` is the frozen TASK-04 projection from ``snapshot_ref``.
    ``device_labels`` is derived only from the same frozen snapshot (``kind``
    and ``device_sequence``); it never reflects a later rename or new device.
    """

    test_id: UUIDv7
    source_device_id: UUIDv7
    destination_device_id: UUIDv7
    snapshot_id: UUIDv7
    base_state_revision: int = Field(ge=1)
    base_simulation_revision: int = Field(ge=1)
    current_state_revision: int = Field(ge=1)
    current_simulation_revision: int = Field(ge=1)
    schema_version: str = Field(min_length=1, max_length=16)
    configuration_digest: str = Field(pattern=r"^[0-9a-f]{64}$")
    freshness: AIEvidenceFreshness
    aggregate_outcome: AggregateOutcome | None = None
    execution_status: ExecutionStatus
    observation_status: ObservationStatus
    statistics: SimulationStatistics
    requests: list[SimulationRequestContext] = Field(max_length=4)
    primary_diagnostics: list[SimulationDiagnosticContext] = Field(
        max_length=MAX_PRIMARY_DIAGNOSTICS
    )
    warning_codes: list[str] = Field(default_factory=list)
    device_labels: dict[str, str] = Field(default_factory=dict)
    configuration: dict[str, Any]


class ProjectDeviceContext(AIContractModel):
    device_id: UUIDv7
    kind: str
    display_name: str
    default_gateway_ipv4: str | None = None


class ProjectInterfaceContext(AIContractModel):
    interface_id: UUIDv7
    device_id: UUIDv7
    display_name: str
    admin_state: str
    ipv4_address: str | None = None
    ipv4_prefix_length: int | None = Field(default=None, ge=1, le=30)


class ProjectConnectionContext(AIContractModel):
    connection_id: UUIDv7
    interface_a_id: UUIDv7
    interface_b_id: UUIDv7
    cable_type: str


class ProjectStaticRouteContext(AIContractModel):
    route_id: UUIDv7
    router_device_id: UUIDv7
    destination_network: str
    prefix_length: int = Field(ge=0, le=32)
    next_hop_ipv4: str


class ProjectContext(AIContractModel):
    """Current committed configuration projected for AI context only."""

    state_revision: int = Field(ge=1)
    simulation_revision: int = Field(ge=1)
    devices: list[ProjectDeviceContext] = Field(max_length=30)
    interfaces: list[ProjectInterfaceContext] = Field(max_length=180)
    connections: list[ProjectConnectionContext] = Field(max_length=50)
    static_routes: list[ProjectStaticRouteContext] = Field(max_length=200)


class AIContext(AIContractModel):
    """Validated, read-only context assembled before any inference call."""

    project_id: UUIDv7 | None = None
    project_state_revision: int | None = Field(default=None, ge=1)
    project_simulation_revision: int | None = Field(default=None, ge=1)
    scope: AIContextScope
    project: ProjectContext | None = None
    simulation: SimulationEvidenceContext | None = None
    conversation: list[ConversationTurn] = Field(
        default_factory=list, max_length=MAX_CONVERSATION_TURNS
    )
    # TASK-09 defines the self-hosted retrieval design. TASK-08 never consults a
    # knowledge base or embedding index.
    retrieval_status: Literal["NOT_CONFIGURED"] = "NOT_CONFIGURED"

    @model_validator(mode="after")
    def _scope_payload_rules(self) -> Self:
        if self.scope is AIContextScope.GENERAL:
            if any(
                value is not None
                for value in (
                    self.project_id,
                    self.project_state_revision,
                    self.project_simulation_revision,
                    self.project,
                    self.simulation,
                )
            ):
                raise ValueError("GENERAL context must not include project or simulation data")
            return self

        if (
            self.project_id is None
            or self.project_state_revision is None
            or self.project_simulation_revision is None
        ):
            raise ValueError(f"{self.scope.value} context requires project identity and revisions")

        if self.scope is AIContextScope.SIMULATION:
            if self.simulation is None:
                raise ValueError("SIMULATION context requires simulation evidence")
            if self.project is not None:
                raise ValueError("SIMULATION context must not mix current project config")
            if self.simulation.current_state_revision != self.project_state_revision:
                raise ValueError("simulation context current state revision does not match")
            if self.simulation.current_simulation_revision != self.project_simulation_revision:
                raise ValueError("simulation context current simulation revision does not match")
        else:
            if self.project is None:
                raise ValueError("PROJECT context requires project configuration")
            if self.simulation is not None:
                raise ValueError("PROJECT context must not include simulation evidence")
            if self.project.state_revision != self.project_state_revision:
                raise ValueError("project context state revision does not match")
            if self.project.simulation_revision != self.project_simulation_revision:
                raise ValueError("project context simulation revision does not match")
        return self


class InstructionPacket(AIContractModel):
    """Model-agnostic prompt boundary assembled by the Context Builder.

    TASK-09 may translate this packet into a runtime-specific prompt, but the
    authoritative facts and safety instructions live here, outside the model.
    """

    contract_version: Literal["1.0.0"] = AI_CONTRACT_VERSION
    task_type: AITaskType
    context: AIContext
    user_question: str
    system_instructions: list[str]
    output_requirements: list[str]


class AIPracticeQuestion(AIContractModel):
    """A practice question grounded in current project facts."""

    question: str = Field(min_length=1, max_length=1_000)
    expected_answer: str = Field(min_length=1, max_length=1_000)
    grounding_refs: list[str] = Field(default_factory=list, max_length=10)


class RuntimeOutput(AIContractModel):
    """Content returned by an ``InferenceRuntime`` before grounding is attached.

    The runtime deliberately cannot supply revisions, aggregate outcomes,
    diagnostic codes or warning codes.  The Gateway derives those from context.
    """

    status: AIResponseStatus
    answer: str = Field(min_length=1, max_length=8_000)
    explanation: str | None = Field(default=None, max_length=8_000)
    troubleshooting_steps: list[str] = Field(
        default_factory=list, max_length=MAX_TROUBLESHOOTING_STEPS
    )
    practice_questions: list[AIPracticeQuestion] = Field(
        default_factory=list, max_length=MAX_PRACTICE_QUESTIONS
    )
    refusal_reason: str | None = Field(default=None, max_length=128)
    unavailable_reason: str | None = Field(default=None, max_length=128)
    notice: str | None = Field(default=None, max_length=1_000)


class ResponseGrounding(AIContractModel):
    """Backend-derived provenance; never supplied by the model runtime."""

    context_scope: AIContextScope
    project_id: UUIDv7 | None = None
    project_state_revision: int | None = Field(default=None, ge=1)
    project_simulation_revision: int | None = Field(default=None, ge=1)
    test_id: UUIDv7 | None = None
    snapshot_id: UUIDv7 | None = None
    result_base_simulation_revision: int | None = Field(default=None, ge=1)
    evidence_freshness: AIEvidenceFreshness
    aggregate_outcome: AggregateOutcome | None = None
    diagnostic_codes: list[str] = Field(default_factory=list)
    warning_codes: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def _scope_provenance_rules(self) -> Self:
        if self.context_scope is AIContextScope.GENERAL:
            if any(
                value is not None
                for value in (
                    self.project_id,
                    self.project_state_revision,
                    self.project_simulation_revision,
                    self.test_id,
                    self.snapshot_id,
                    self.result_base_simulation_revision,
                    self.aggregate_outcome,
                )
            ):
                raise ValueError("GENERAL grounding must not carry project or simulation fields")
            if self.diagnostic_codes or self.warning_codes:
                raise ValueError("GENERAL grounding must not carry evidence codes")
            if self.evidence_freshness is not AIEvidenceFreshness.NOT_APPLICABLE:
                raise ValueError("GENERAL grounding freshness must be NOT_APPLICABLE")
            return self

        if (
            self.project_id is None
            or self.project_state_revision is None
            or self.project_simulation_revision is None
        ):
            raise ValueError(
                f"{self.context_scope.value} grounding requires project identity and revisions"
            )

        if self.context_scope is AIContextScope.PROJECT:
            if any(
                value is not None
                for value in (
                    self.test_id,
                    self.snapshot_id,
                    self.result_base_simulation_revision,
                    self.aggregate_outcome,
                )
            ):
                raise ValueError("PROJECT grounding must not carry simulation evidence")
            if self.diagnostic_codes or self.warning_codes:
                raise ValueError("PROJECT grounding must not carry evidence codes")
            if self.evidence_freshness is not AIEvidenceFreshness.CURRENT:
                raise ValueError("PROJECT grounding freshness must be CURRENT")
            return self

        if self.test_id is None or self.snapshot_id is None:
            raise ValueError("SIMULATION grounding requires test and snapshot identity")
        if self.result_base_simulation_revision is None:
            raise ValueError("SIMULATION grounding requires the snapshot base revision")
        if self.evidence_freshness not in {
            AIEvidenceFreshness.CURRENT,
            AIEvidenceFreshness.STALE,
        }:
            raise ValueError("SIMULATION grounding freshness must be CURRENT or STALE")
        return self


class AIRuntimeDescriptor(AIContractModel):
    """Replaceable runtime identity; no external AI API is ever permitted."""

    kind: Literal["DETERMINISTIC_TEMPLATE"] = "DETERMINISTIC_TEMPLATE"
    model_id: str | None = None
    external_api: Literal[False] = False


class AIResponse(AIContractModel):
    """Versioned response returned to Unity after validation."""

    contract_version: Literal["1.0.0"] = AI_CONTRACT_VERSION
    request_id: UUIDv7
    task_type: AITaskType
    context_scope: AIContextScope
    status: AIResponseStatus
    answer: str = Field(min_length=1, max_length=8_000)
    explanation: str | None = Field(default=None, max_length=8_000)
    troubleshooting_steps: list[str] = Field(
        default_factory=list, max_length=MAX_TROUBLESHOOTING_STEPS
    )
    practice_questions: list[AIPracticeQuestion] = Field(
        default_factory=list, max_length=MAX_PRACTICE_QUESTIONS
    )
    grounding: ResponseGrounding
    runtime: AIRuntimeDescriptor
    refusal_reason: str | None = Field(default=None, max_length=128)
    unavailable_reason: str | None = Field(default=None, max_length=128)
    notice: str | None = Field(default=None, max_length=1_000)

    @model_validator(mode="after")
    def _status_and_task_invariants(self) -> Self:
        if self.status is AIResponseStatus.OK:
            if self.refusal_reason is not None or self.unavailable_reason is not None:
                raise ValueError("OK responses must not carry refusal/unavailable reasons")
        elif self.status is AIResponseStatus.REFUSED:
            if self.refusal_reason is None:
                raise ValueError("REFUSED responses require refusal_reason")
            if self.unavailable_reason is not None:
                raise ValueError("REFUSED responses must not carry unavailable_reason")
        else:
            if self.unavailable_reason is None:
                raise ValueError("UNAVAILABLE responses require unavailable_reason")
            if self.refusal_reason is not None:
                raise ValueError("UNAVAILABLE responses must not carry refusal_reason")

        if self.task_type is not AITaskType.PRACTICE_GENERATION and self.practice_questions:
            raise ValueError("practice_questions are only valid for PRACTICE_GENERATION")
        if (
            self.task_type is AITaskType.PRACTICE_GENERATION
            and self.status is AIResponseStatus.OK
            and not self.practice_questions
        ):
            raise ValueError("OK practice responses require at least one question")
        if self.task_type is not AITaskType.TROUBLESHOOTING and self.troubleshooting_steps:
            raise ValueError("troubleshooting_steps are only valid for TROUBLESHOOTING")
        if (
            self.task_type is AITaskType.TROUBLESHOOTING
            and self.status is AIResponseStatus.OK
            and self.grounding.aggregate_outcome in {"FAILURE", "PARTIAL_SUCCESS"}
            and not self.troubleshooting_steps
        ):
            raise ValueError("failed troubleshooting responses require guided steps")
        return self
