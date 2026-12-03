# EXAMPLES-05 — Request and Response Examples

| Field | Value |
|---|---|
| Contract version | `1.0.0` |
| Machine-readable examples | `docs/task08/examples/*.json` |
| Validation test | `tests/unit/ai/test_examples.py` |

All example files are validated against `AIRequest` or `AIResponse` by the test
suite. They are illustrative, not fixtures for a real project.

## 1. Troubleshooting a failed Ping

`POST /api/v1/ai-requests`

```json
{
  "contract_version": "1.0.0",
  "request_id": "019a6000-0000-7000-8000-000000000001",
  "task_type": "TROUBLESHOOTING",
  "context_scope": "SIMULATION",
  "question": "Why did my ping from PC-A to PC-B fail?",
  "project_id": "019a6000-0000-7000-8000-000000000003",
  "test_id": "019a6000-0000-7000-8000-000000000002",
  "conversation": []
}
```

Response (`data` field only; the real response also has `meta`):

```json
{
  "contract_version": "1.0.0",
  "request_id": "019a6000-0000-7000-8000-000000000001",
  "task_type": "TROUBLESHOOTING",
  "context_scope": "SIMULATION",
  "status": "OK",
  "answer": "The deterministic Simulation Engine recorded FAILURE: 0 of 4 Echo Requests received matching replies.",
  "explanation": "The deterministic Simulation Engine recorded FAILURE: 0 of 4 Echo Requests received matching replies. Recorded primary diagnostics: NO_MATCHING_ROUTE on the forward path at R1.",
  "troubleshooting_steps": [
    "Recorded NO_MATCHING_ROUTE: check for a route matching the destination network."
  ],
  "practice_questions": [],
  "grounding": {
    "context_scope": "SIMULATION",
    "project_id": "019a6000-0000-7000-8000-000000000003",
    "project_state_revision": 12,
    "project_simulation_revision": 10,
    "test_id": "019a6000-0000-7000-8000-000000000002",
    "snapshot_id": "019a6000-0000-7000-8000-000000000004",
    "result_base_simulation_revision": 10,
    "evidence_freshness": "CURRENT",
    "aggregate_outcome": "FAILURE",
    "diagnostic_codes": [
      "NO_MATCHING_ROUTE"
    ],
    "warning_codes": []
  },
  "runtime": {
    "kind": "DETERMINISTIC_TEMPLATE",
    "model_id": null,
    "external_api": false
  },
  "refusal_reason": null,
  "unavailable_reason": null,
  "notice": null
}
```

The `aggregate_outcome`, diagnostics, snapshot, and revisions are copied from
the stored Ping result and snapshot. The runtime cannot change them.

## 2. Practice questions from the current project

```json
{
  "contract_version": "1.0.0",
  "request_id": "019a6000-0000-7000-8000-000000000011",
  "task_type": "PRACTICE_GENERATION",
  "context_scope": "PROJECT",
  "question": "Give me practice questions about this topology.",
  "project_id": "019a6000-0000-7000-8000-000000000003",
  "conversation": []
}
```

The response contains `practice_questions`, each with a verifiable
`expected_answer` and `grounding_refs` restricted to IDs present in the supplied
project context. See
[`examples/response-practice.json`](examples/response-practice.json).

## 3. General concept question before TASK-09

Before a local model is selected, general tutoring cannot be produced. The
contract returns a structured refusal rather than pretending to answer:

General concept questions use `context_scope: "GENERAL"` and supply no
`project_id`, so the backend never reads project or simulation state for them:

```json
{
  "request_id": "019a6000-0000-7000-8000-000000000021",
  "task_type": "CONCEPT_EXPLANATION",
  "context_scope": "GENERAL",
  "question": "What is ARP and why is it needed on a local network?",
  "conversation": []
}
```

Full request/response:
[`examples/response-refused-general.json`](examples/response-refused-general.json) and
[`examples/request-general.json`](examples/request-general.json). The refusal
response carries no project or simulation provenance (all `null` fields) and
`evidence_freshness: "NOT_APPLICABLE"`.

The refusal response (`data` field only) is:

```json
{
  "status": "REFUSED",
  "refusal_reason": "MODEL_NOT_SELECTED",
  "grounding": {
    "context_scope": "GENERAL",
    "evidence_freshness": "NOT_APPLICABLE",
    "aggregate_outcome": null,
    "diagnostic_codes": [],
    "warning_codes": []
  },
  "runtime": {
    "kind": "DETERMINISTIC_TEMPLATE",
    "model_id": null,
    "external_api": false
  }
}
```

Full request/response:
[`examples/response-refused-general.json`](examples/response-refused-general.json).

## 4. Unavailable runtime

If the runtime raises, or its output fails grounding validation, the Gateway
returns HTTP `200` with:

```json
{
  "status": "UNAVAILABLE",
  "unavailable_reason": "RUNTIME_UNAVAILABLE",
  "answer": "AI assistance is unavailable right now. The deterministic Simulation Engine result is unchanged and remains the authoritative outcome.",
  "grounding": { "...": "authoritative evidence unchanged" }
}
```

`RESPONSE_VALIDATION_FAILED` is used when generated text contradicts the
recorded outcome, claims a mutation, or references unknown project facts.

## 5. Error examples

| Situation | HTTP | Error code |
|---|---|---|
| Task/scope mismatch | `422` | `VALIDATION_ERROR` |
| Unknown project | `404` | `NOT_FOUND` |
| Unknown `test_id` | `404` | `NOT_FOUND` |
| `test_id` from another project | `404` | `NOT_FOUND` |
| Corrupt/missing snapshot | `500` | `INTERNAL_ERROR` |

Errors use the existing TASK-07 envelope:

```json
{
  "error": {
    "code": "NOT_FOUND",
    "message": "Ping result ... does not exist in project ...",
    "details": {},
    "request_id": "..."
  }
}
```
