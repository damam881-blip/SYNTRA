"""TASK-08: committed JSON Schema snapshots match the versioned contract."""

from __future__ import annotations

import json
from pathlib import Path

from app.modules.ai.contracts import AIRequest, AIResponse

DOCS = Path(__file__).resolve().parents[3] / "docs" / "task08"


def _load(name: str) -> dict:
    return json.loads((DOCS / name).read_text(encoding="utf-8"))


def test_request_schema_snapshot_matches_contract():
    assert _load("ai-request-v1.schema.json") == AIRequest.model_json_schema()


def test_response_schema_snapshot_matches_contract():
    assert _load("ai-response-v1.schema.json") == AIResponse.model_json_schema()
