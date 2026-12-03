"""TASK-08 request/response contract invariants."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from app.db.base import uuid7
from app.modules.ai.contracts import (
    AIContextScope,
    AIRequest,
    AIResponseStatus,
    AITaskType,
    ConversationTurn,
)


def _request(**overrides):
    values = {
        "request_id": str(uuid7()),
        "task_type": AITaskType.TROUBLESHOOTING,
        "context_scope": AIContextScope.SIMULATION,
        "question": "Why did the ping fail?",
        "project_id": str(uuid7()),
        "test_id": str(uuid7()),
    }
    values.update(overrides)
    return AIRequest(**values)


def test_valid_troubleshooting_request_is_accepted():
    request = _request()
    assert request.contract_version == "1.0.0"
    assert request.task_type is AITaskType.TROUBLESHOOTING
    assert request.context_scope is AIContextScope.SIMULATION
    assert request.project_id is not None
    assert request.test_id is not None


def test_troubleshooting_requires_simulation_scope():
    with pytest.raises(ValidationError):
        _request(
            context_scope=AIContextScope.GENERAL,
            project_id=None,
            test_id=None,
        )


def test_troubleshooting_requires_project_id():
    with pytest.raises(ValidationError):
        _request(project_id=None)


def test_troubleshooting_requires_test_id():
    with pytest.raises(ValidationError):
        _request(test_id=None)


def test_practice_requires_project_scope_and_no_test_id():
    with pytest.raises(ValidationError):
        _request(
            task_type=AITaskType.PRACTICE_GENERATION,
            context_scope=AIContextScope.SIMULATION,
        )
    with pytest.raises(ValidationError):
        _request(
            task_type=AITaskType.PRACTICE_GENERATION,
            context_scope=AIContextScope.PROJECT,
        )


def test_practice_requires_project_id():
    with pytest.raises(ValidationError):
        _request(
            task_type=AITaskType.PRACTICE_GENERATION,
            context_scope=AIContextScope.PROJECT,
            project_id=None,
            test_id=None,
        )


def test_concept_explanation_is_general_only():
    with pytest.raises(ValidationError):
        _request(
            task_type=AITaskType.CONCEPT_EXPLANATION,
            context_scope=AIContextScope.PROJECT,
            test_id=None,
        )


def test_concept_explanation_does_not_require_or_allow_a_project():
    request = _request(
        task_type=AITaskType.CONCEPT_EXPLANATION,
        context_scope=AIContextScope.GENERAL,
        project_id=None,
        test_id=None,
    )
    assert request.project_id is None
    assert request.test_id is None

    with pytest.raises(ValidationError):
        _request(
            task_type=AITaskType.CONCEPT_EXPLANATION,
            context_scope=AIContextScope.GENERAL,
            project_id=str(uuid7()),
            test_id=None,
        )


def test_general_chat_must_not_carry_project_or_test_id():
    request = _request(
        task_type=AITaskType.NETWORKING_CHAT,
        context_scope=AIContextScope.GENERAL,
        project_id=None,
        test_id=None,
    )
    assert request.project_id is None

    with pytest.raises(ValidationError):
        _request(
            task_type=AITaskType.NETWORKING_CHAT,
            context_scope=AIContextScope.GENERAL,
            project_id=None,
        )
    with pytest.raises(ValidationError):
        _request(
            task_type=AITaskType.NETWORKING_CHAT,
            context_scope=AIContextScope.GENERAL,
            project_id=str(uuid7()),
            test_id=None,
        )


def test_project_chat_requires_project_and_rejects_test_id():
    request = _request(
        task_type=AITaskType.NETWORKING_CHAT,
        context_scope=AIContextScope.PROJECT,
        test_id=None,
    )
    assert request.project_id is not None

    with pytest.raises(ValidationError):
        _request(
            task_type=AITaskType.NETWORKING_CHAT,
            context_scope=AIContextScope.PROJECT,
            project_id=None,
            test_id=None,
        )
    with pytest.raises(ValidationError):
        _request(
            task_type=AITaskType.NETWORKING_CHAT,
            context_scope=AIContextScope.PROJECT,
        )


def test_simulation_chat_requires_project_and_test_id():
    request = _request(
        task_type=AITaskType.NETWORKING_CHAT,
        context_scope=AIContextScope.SIMULATION,
    )
    assert request.project_id is not None
    assert request.test_id is not None

    with pytest.raises(ValidationError):
        _request(
            task_type=AITaskType.NETWORKING_CHAT,
            context_scope=AIContextScope.SIMULATION,
            test_id=None,
        )
    with pytest.raises(ValidationError):
        _request(
            task_type=AITaskType.NETWORKING_CHAT,
            context_scope=AIContextScope.SIMULATION,
            project_id=None,
        )


def test_unknown_fields_are_rejected():
    with pytest.raises(ValidationError):
        _request(unexpected="value")


def test_conversation_is_bounded_and_non_blank():
    turns = [
        ConversationTurn(role="user" if index % 2 == 0 else "assistant", content=f"turn {index}")
        for index in range(8)
    ]
    assert _request(conversation=turns).conversation[-1].content == "turn 7"
    with pytest.raises(ValidationError):
        _request(
            conversation=[
                ConversationTurn(
                    role="user" if index % 2 == 0 else "assistant",
                    content=f"turn {index}",
                )
                for index in range(9)
            ]
        )
    with pytest.raises(ValidationError):
        ConversationTurn(role="user", content="   ")


def test_conversation_structure_starts_with_user_and_alternates():
    with pytest.raises(ValidationError):
        _request(conversation=[ConversationTurn(role="assistant", content="hello")])
    with pytest.raises(ValidationError):
        _request(
            conversation=[
                ConversationTurn(role="user", content="hello"),
                ConversationTurn(role="user", content="again"),
            ]
        )


def test_response_status_enum_is_explicit():
    assert {status.value for status in AIResponseStatus} == {
        "OK",
        "REFUSED",
        "UNAVAILABLE",
    }
