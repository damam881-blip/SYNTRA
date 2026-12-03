"""TASK-08: documented request/response examples stay contract-valid."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from app.modules.ai.contracts import AIRequest, AIResponse

EXAMPLES = Path(__file__).resolve().parents[3] / "docs" / "task08" / "examples"
REQUEST_EXAMPLES = sorted(EXAMPLES.glob("request-*.json"))
RESPONSE_EXAMPLES = sorted(EXAMPLES.glob("response-*.json"))


def test_examples_are_present():
    assert REQUEST_EXAMPLES
    assert RESPONSE_EXAMPLES


@pytest.mark.parametrize("path", REQUEST_EXAMPLES, ids=lambda path: path.stem)
def test_request_example_is_valid(path: Path):
    AIRequest.model_validate(json.loads(path.read_text(encoding="utf-8")))


@pytest.mark.parametrize("path", RESPONSE_EXAMPLES, ids=lambda path: path.stem)
def test_response_example_is_valid(path: Path):
    AIResponse.model_validate(json.loads(path.read_text(encoding="utf-8")))
