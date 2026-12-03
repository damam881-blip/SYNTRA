"""Deterministic intent/task dispatch for TASK-08.

The Gateway does not ask a model to decide whether a request is
context-dependent.  The client declares an explicit ``context_scope`` and the
router validates it against the task family (BR-008 open item resolved
deterministically).  Conversation context is selected here under the TASK-08
privacy/size budget: at most four of the last eight supplied turns.
"""

from __future__ import annotations

from dataclasses import dataclass

from app.modules.ai.contracts import (
    AIContextScope,
    AIRequest,
    AITaskType,
    ConversationTurn,
)

MAX_SELECTED_CONVERSATION_TURNS = 4


@dataclass(frozen=True)
class DispatchPlan:
    """What the Gateway must assemble before invoking any runtime."""

    task_type: AITaskType
    context_scope: AIContextScope
    needs_project_document: bool
    needs_simulation_evidence: bool
    selected_conversation: tuple[ConversationTurn, ...]


def route_request(request: AIRequest) -> DispatchPlan:
    """Validate task/scope pairing and select bounded conversation context."""
    if request.task_type is AITaskType.TROUBLESHOOTING:
        if request.context_scope is not AIContextScope.SIMULATION or request.test_id is None:
            raise ValueError("troubleshooting requires simulation evidence")
    elif request.task_type is AITaskType.PRACTICE_GENERATION:
        if request.context_scope is not AIContextScope.PROJECT:
            raise ValueError("practice generation requires project context")
    elif request.task_type is AITaskType.CONCEPT_EXPLANATION:
        if request.context_scope is not AIContextScope.GENERAL:
            raise ValueError("concept explanations are general requests")
    elif request.context_scope is AIContextScope.SIMULATION and request.test_id is None:
        raise ValueError("simulation chat requires a test_id")

    selected = tuple(request.conversation[-MAX_SELECTED_CONVERSATION_TURNS:])
    return DispatchPlan(
        task_type=request.task_type,
        context_scope=request.context_scope,
        needs_project_document=request.context_scope is AIContextScope.PROJECT,
        needs_simulation_evidence=request.context_scope is AIContextScope.SIMULATION,
        selected_conversation=selected,
    )
