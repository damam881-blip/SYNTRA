"""TASK-08 deterministic intent and conversation selection."""

from __future__ import annotations

from app.db.base import uuid7
from app.modules.ai.contracts import (
    AIContextScope,
    AIRequest,
    AITaskType,
    ConversationTurn,
)
from app.modules.ai.intent import route_request


def test_project_practice_needs_project_document():
    request = AIRequest(
        request_id=str(uuid7()),
        task_type=AITaskType.PRACTICE_GENERATION,
        context_scope=AIContextScope.PROJECT,
        question="Give me practice questions.",
        project_id=str(uuid7()),
    )
    plan = route_request(request)
    assert plan.needs_project_document is True
    assert plan.needs_simulation_evidence is False


def test_simulation_troubleshooting_needs_evidence():
    request = AIRequest(
        request_id=str(uuid7()),
        task_type=AITaskType.TROUBLESHOOTING,
        context_scope=AIContextScope.SIMULATION,
        question="Why did it fail?",
        project_id=str(uuid7()),
        test_id=str(uuid7()),
    )
    plan = route_request(request)
    assert plan.needs_project_document is False
    assert plan.needs_simulation_evidence is True


def test_general_chat_uses_no_context():
    request = AIRequest(
        request_id=str(uuid7()),
        task_type=AITaskType.CONCEPT_EXPLANATION,
        context_scope=AIContextScope.GENERAL,
        question="What is ARP?",
    )
    plan = route_request(request)
    assert plan.needs_project_document is False
    assert plan.needs_simulation_evidence is False


def test_only_last_four_conversation_turns_are_selected():
    request = AIRequest(
        request_id=str(uuid7()),
        task_type=AITaskType.CONCEPT_EXPLANATION,
        context_scope=AIContextScope.GENERAL,
        question="What is ARP?",
        conversation=[
            ConversationTurn(
                role="user" if index % 2 == 0 else "assistant",
                content=f"turn {index}",
            )
            for index in range(6)
        ],
    )
    plan = route_request(request)
    assert [turn.content for turn in plan.selected_conversation] == [
        "turn 2",
        "turn 3",
        "turn 4",
        "turn 5",
    ]
