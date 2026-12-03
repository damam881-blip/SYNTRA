# AI-CONTRACT-01 — Request/Response Contract v1.0.0

| Field | Value |
|---|---|
| Contract version | `1.0.0` |
| Models | `app/modules/ai/contracts.py` |
| Frozen schemas | `docs/task08/ai-request-v1.schema.json`, `docs/task08/ai-response-v1.schema.json` |
| Envelope | Existing TASK-07 `ApiEnvelope[T]` with `data`/`meta` |
| Strictness | Every model uses `extra="forbid"` |

## 1. Contract philosophy

The contract has two layers:

1. **Authoritative facts** — simulation results, revisions, diagnostics, and
   warnings. These are copied from the deterministic backend and validated.
2. **Generated language** — answer, explanation, troubleshooting steps, and
   practice questions. This text is never allowed to become the source of
   network truth.

`AIResponse.grounding` is constructed by the Gateway from `AIContext`. A runtime
cannot supply, override, or omit any grounding field.

## 2. Enumerations

| Enum | Values | Meaning |
|---|---|---|
| `AITaskType` | `TROUBLESHOOTING`, `NETWORKING_CHAT`, `CONCEPT_EXPLANATION`, `PRACTICE_GENERATION` | Task family dispatched by the Gateway |
| `AIContextScope` | `GENERAL`, `PROJECT`, `SIMULATION` | Explicit context selection (resolves BR-008 open item deterministically) |
| `AIResponseStatus` | `OK`, `REFUSED`, `UNAVAILABLE` | AI outcome, never a simulation outcome |
| `AIEvidenceFreshness` | `CURRENT`, `STALE`, `NOT_APPLICABLE` | Whether evidence matches the current simulation revision |

## 3. Request invariants

`AIRequest` requires:

- `contract_version = "1.0.0"`;
- a UUIDv7 `request_id`;
- a non-empty `question` (max 4,000 characters);
- optional `project_id` and `test_id` with scope-specific rules;
- at most 8 conversation turns (max 2,000 characters each), starting with a
  `user` turn and alternating `user`/`assistant` thereafter.

Task/scope pairing is enforced structurally:

| Task | Scope | `project_id` | `test_id` |
|---|---|---|---|
| `TROUBLESHOOTING` | `SIMULATION` | Required | Required UUIDv7 |
| `NETWORKING_CHAT` | `GENERAL` | Forbidden | Forbidden |
| `NETWORKING_CHAT` | `PROJECT` | Required | Forbidden |
| `NETWORKING_CHAT` | `SIMULATION` | Required | Required UUIDv7 |
| `CONCEPT_EXPLANATION` | `GENERAL` | Forbidden | Forbidden |
| `PRACTICE_GENERATION` | `PROJECT` | Required | Forbidden |

`GENERAL` requests need no project and perform no project or simulation read.
`PROJECT` and `SIMULATION` requests require a project ID. A `SIMULATION` request
without a `test_id` is rejected, as is a `test_id` on a `GENERAL`/`PROJECT`
request. Unknown fields are rejected.

## 4. Context models

`AIContext` carries only what the selected scope permits:

- `ProjectContext`: current committed devices, interfaces, connections, and
  static routes plus `state_revision` and `simulation_revision`;
- `SimulationEvidenceContext`: the immutable TASK-05 Ping result projection plus
  the frozen TASK-04 snapshot configuration and provenance;
- bounded conversation turns;
- `retrieval_status = "NOT_CONFIGURED"` until TASK-09 decides whether retrieval
  is justified.

`AIContext` makes project identity and revisions optional only for `GENERAL`.
A scope validator enforces that `SIMULATION` carries no current project
configuration, `PROJECT` carries no simulation evidence, and `GENERAL` carries
no project identity, revisions, configuration, or simulation evidence. This
prevents revision mixing (BR-008, NFR-005) and lets `GENERAL` work without an
open project.

## 5. Response invariants

`AIResponse` requires:

- matching `contract_version`, `request_id`, `task_type`, and `context_scope`;
- a non-empty `answer` (max 8,000 characters);
- at most 10 troubleshooting steps;
- at most 10 practice questions;
- backend-derived `grounding`;
- a runtime descriptor with `external_api = false`.

Status rules:

| Status | Required | Forbidden |
|---|---|---|
| `OK` | Normal content | `refusal_reason`, `unavailable_reason` |
| `REFUSED` | `refusal_reason` | `unavailable_reason` |
| `UNAVAILABLE` | `unavailable_reason` | `refusal_reason` |

Task rules:

- `practice_questions` only on `PRACTICE_GENERATION`;
- an `OK` practice response needs at least one question;
- `troubleshooting_steps` only on `TROUBLESHOOTING`;
- an `OK` troubleshooting response for `FAILURE`/`PARTIAL_SUCCESS` needs at
  least one guided step.

## 6. Grounding authority

`ResponseGrounding` contains:

```text
context_scope, project_id,
project_state_revision, project_simulation_revision,
test_id, snapshot_id, result_base_simulation_revision,
evidence_freshness, aggregate_outcome,
diagnostic_codes, warning_codes
```

For `SIMULATION`, the Gateway copies exactly:

- `test_id` from the stored Ping result;
- `snapshot_id` from the immutable snapshot reference;
- `result_base_simulation_revision` from the snapshot;
- `evidence_freshness = CURRENT` when the snapshot's base simulation revision
  equals the project's current simulation revision, otherwise `STALE`;
- `aggregate_outcome` from the stored Ping result;
- `diagnostic_codes` from recorded primary diagnostics;
- `warning_codes` from recorded derived warnings.

For `PROJECT`, simulation fields are `null`, code lists are empty, and
freshness is `CURRENT` (the project document was read at one revision).
For `GENERAL`, freshness is `NOT_APPLICABLE` and every project/simulation
provenance field is `null`.

## 7. Validation performed by the Gateway

After the runtime returns:

1. Rebuild `AIResponse` with Gateway-derived grounding.
2. Reject identity mismatches (`request_id`, task, scope, test ID).
3. Reject grounding that does not mirror the authoritative context.
4. Reject simulation grounding on non-simulation responses and vice versa.
5. Reject practice grounding references that are not IDs in the supplied
   project context.
6. Reject mutation claims ("I added/modified/configured ...").
7. Reject direct contradictions of the aggregate outcome, such as "the ping
   succeeded" for a recorded `FAILURE` or "0% packet loss" for
   `PARTIAL_SUCCESS`/`FAILURE`.
8. On any validation failure or runtime exception, return a structured
   `UNAVAILABLE` response that includes the correct grounding and an unchanged
   simulation result.

## 8. Versioning and compatibility

- The version is explicit in both request and response.
- A future incompatible change must increment `contract_version`.
- Additive optional fields may remain in `1.x` only if old clients can omit
  them and strict validation remains satisfied.
- The JSON Schema snapshots are tested against the Pydantic models, so the
  published contract cannot drift silently.

## 9. Schema snapshots

- `ai-request-v1.schema.json` — generated from `AIRequest.model_json_schema()`.
- `ai-response-v1.schema.json` — generated from `AIResponse.model_json_schema()`.
- `tests/unit/ai/test_contract_snapshot.py` fails if either file drifts.
