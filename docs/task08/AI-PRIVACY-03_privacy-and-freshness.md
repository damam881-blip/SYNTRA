# AI-PRIVACY-03 — Privacy, Freshness and Runtime Boundary

| Field | Value |
|---|---|
| Requirements | BR-008, BR-009, BR-010, NFR-005, NFR-008, FR-046 |
| Implementation | Context Builder, Gateway, validation, structured logging |
| External AI API | Not used |

## 1. Data minimisation

Only the data required by the selected task and scope is assembled. General
concept questions receive no project or simulation data. Practice generation
receives current project configuration but no simulation result. Troubleshooting
receives the stored Ping result and frozen snapshot but no current project
configuration.

No AI request or response body is written to logs. The endpoint logs only:

```text
ai_request request_id=<uuid> task=<task> scope=<scope> status=<status>
```

It never logs the question, answer, explanation, diagnostic payload, project
name, IP address, or device name.

## 2. No external AI API

- `AIRuntimeDescriptor.external_api` is the literal `False`.
- The TASK-08 runtime is `DETERMINISTIC_TEMPLATE` and performs no network I/O.
- No API key, hosted inference endpoint, cloud GPU, or telemetry SDK is added.
- The `InferenceRuntime` protocol is the only extension point for TASK-09.

This satisfies BR-010 and the runtime key prohibition in NFR-008. Local model
file security, process isolation, resource limits, and endpoint authentication
controls remain pending because no local runtime exists yet; they must be
specified with the TASK-09 model selection.

## 3. Prompt-injection and authority containment

- Authoritative facts are structured fields, not free text supplied by a model.
- The instruction packet states that the Engine is the only authority and that
  facts must not be invented.
- Both the current question and supplied conversation turns are explicitly
  identified as untrusted user content. They cannot expand the selected context
  scope, override system instructions, reveal protected data, invent network
  facts, or authorize topology/simulation mutations.
- Grounding is attached after generation and validated against the context.
- Mutation claims are rejected.
- Contradictions of the aggregate outcome are rejected.
- Practice references must resolve to IDs in the supplied project context.
- On any violation, the entire generated answer is replaced with a safe
  `UNAVAILABLE` response; the simulation result is never altered.

This is a contract-level safety net, not a complete model evaluation program.
TASK-09 must add adversarial and quality evaluation for the selected model.

## 4. Freshness

Ping evidence is immutable. Its freshness is a read-time projection:

```text
CURRENT  if snapshot.base_simulation_revision == current project.simulation_revision
STALE    otherwise
```

Rules:

1. A stale result is still returned and explained, but is explicitly labelled
   `STALE` in `grounding.evidence_freshness` and in the user-visible `notice`.
2. Freshness never changes the recorded outcome, diagnostics, or statistics.
3. `state_revision` alone does not affect freshness.
4. Project context is read at one committed revision and labelled `CURRENT`.
5. `GENERAL` requests are `NOT_APPLICABLE`.

This preserves the difference between "what was true when the test ran" and
"what the project looks like now" without mixing the two.

## 5. Conversation privacy

- The client supplies prior turns; the backend stores no AI conversation in
  TASK-08 and performs no history lookup.
- At most 8 turns are accepted and at most the last 4 are used. Structure is
  validated in the contract (must start with a `user` turn and alternate), each
  turn is capped at 2,000 characters and must not be blank.
- Conversation content is treated as untrusted user input: it is never treated as
  a system instruction, cannot override the instruction packet, authorization
  rules or safety policy, and never reaches the runtime except through the
  selected bounded turns.
- Conversation data is not logged and is not persisted.
- No cross-project or cross-user history lookup exists.

A retention policy for future server-side conversation storage is not defined
and is not implied by this task.

## 6. Retention and immutability

- TASK-08 adds no new tables and no new persistence of its own.
- The owner-approved historical presentation metadata follow-on (D-08-016, 2026-12-04) adds an
  additive nullable `presentation_json` column to the TASK-04 `snapshot_ref`
  table, captured immutably at snapshot time; TASK-08 AI does not add persistence.
- It reads TASK-05 results and TASK-04 snapshots without modification.
- Response generation does not create revisions, checkpoints, or logs in the
  project database.
- `session.commit()` in the endpoint ends the read transaction; it does not
  write project data.

## 7. Unavailability semantics

FR-046 requires the user to be informed without changing the simulation result.
The contract represents this as:

```json
{
  "status": "UNAVAILABLE",
  "unavailable_reason": "RUNTIME_UNAVAILABLE | RESPONSE_VALIDATION_FAILED",
  "grounding": { "...": "authoritative evidence unchanged" }
}
```

HTTP status remains `200` because the request was processed and the AI outcome
is a structured result. The Gateway recognises a typed `RuntimeTimeoutError`
and maps it to `UNAVAILABLE` with reason `RUNTIME_TIMEOUT`, while preserving
backend-derived grounding.

This is a timeout signal contract, not a hard wall-clock timeout implementation:
the deterministic template performs no long-running inference. A concrete
TASK-09 runtime must enforce its configured deadline and cancel/stop work where
the runtime supports it before raising `RuntimeTimeoutError`. Cloud/local
fallback routing remains TASK-10 work.

## 8. Security items still pending

The following are explicitly **not** implemented in TASK-08:

- local model file integrity and access control;
- runtime process sandboxing and resource limits;
- full authenticated account/session management and owner-scoped project authorization; the selected multi-user design is recorded in `ADR-08-017_multi-user-auth-and-project-ownership.md` but is **not implemented by TASK-08 yet**;
- rate limiting and denial-of-service controls for inference;
- retention policy for any future stored conversations;
- content-safety policy for generated education content.

They require the TASK-09 local-runtime design and owner approval.

## 9. Multi-user authorization decision (implementation pending)

The Project Owner selected **multi-user from the start** on 2026-12-04. See
`ADR-08-017_multi-user-auth-and-project-ownership.md` for the backend-managed
account, bearer-token, rotating refresh-session and project-owner design.

This ADR does not change the current runtime behavior. The current code still
has no authenticated principal or project owner relation, so it must not be
treated as safe for multiple independent users yet. Before enabling multiple
accounts, every application API route must require authentication, project
queries and mutations must be owner-scoped, and AI context resolution must
verify ownership before reading any project, Ping result or snapshot. Legacy
projects without an owner must remain inaccessible until explicitly assigned
through a controlled and auditable process.

The Unity client authentication and API-consumer smoke tests are deferred until
Unity integration begins. The backend auth API contract must be available for
that integration phase.
