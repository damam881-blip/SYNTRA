# DECISIONS-04 — TASK-08 Design Decision Register

| Field | Value |
|---|---|
| Date | 2026-12-04 (final reconciliation, owner presentation decision) |
| Status | **COMPLETE — IMPLEMENTED, DOCUMENTED, AND VERIFIED** (owner sign-off 2026-12-04; final verification: 663 passed, Ruff clean, 186 files formatted; historical display-name migration and tests included) |
| Basis | Approved requirements plus the TASK-08 package description |
| Constraint | No standalone official TASK-08 specification was available |

Each decision below is either directly derived from an approved requirement or
is a design choice needed to implement it. The "Status" column distinguishes
them.

## Summary

| ID | Decision | Owner decision | Implementation status |
|---|---|---|---|
| D-08-001 | AI endpoint is read-only at `POST /api/v1/ai-requests` with optional `project_id` | **APPROVED** (revised shape; owner-confirmed 2026-12-04) | **IMPLEMENTED + VERIFIED** |
| D-08-002 | One unified endpoint with an explicit `task_type` | **APPROVED** | **IMPLEMENTED + VERIFIED** |
| D-08-003 | Client declares `context_scope`; no model-based classifier | **APPROVED** (BR-008 open item resolved by this decision) | **IMPLEMENTED + VERIFIED** |
| D-08-004 | Gateway attaches grounding; runtime cannot supply it | **APPROVED** (BR-009, NFR-005) | **IMPLEMENTED + VERIFIED** |
| D-08-005 | Structured `UNAVAILABLE` is HTTP `200`, not an HTTP error | **APPROVED** | **IMPLEMENTED + VERIFIED** |
| D-08-006 | Deterministic template runtime, no model selection | **APPROVED** (TASK-08 scope) | **IMPLEMENTED + VERIFIED** (interim `DETERMINISTIC_TEMPLATE`; not the Local AI fallback) |
| D-08-007 | Conversation budget: accept 8, use last 4, validate structure | **APPROVED** | **IMPLEMENTED + VERIFIED** |
| D-08-008 | No retrieval/embeddings; `retrieval_status = NOT_CONFIGURED` | **APPROVED** (TASK-09 scope) | **IMPLEMENTED + VERIFIED** (retrieval not implemented; TASK-09) |
| D-08-009 | Project context limits reject rather than truncate | **APPROVED** | **IMPLEMENTED + VERIFIED** |
| D-08-010 | Contract version is `1.0.0` and schemas are frozen snapshots | **APPROVED** | **IMPLEMENTED + VERIFIED** |
| D-08-011 | Context is committed before inference | **APPROVED** (NFR-005) | **IMPLEMENTED + VERIFIED** |
| D-08-012 | Minimal response-safety phrase checks are included | **APPROVED** | **IMPLEMENTED + VERIFIED** |
| D-08-013 | `GENERAL` requests require no project; `PROJECT`/`SIMULATION` require `project_id` | **APPROVED** | **IMPLEMENTED + VERIFIED** |
| D-08-014 | Frozen snapshot device labels; no current-name leakage (F-01 fix) | **APPROVED** | **IMPLEMENTED + VERIFIED** (presentation-first resolution; owner-approved presentation capture 2026-12-04) |
| D-08-016 | Historical presentation metadata via additive nullable `snapshot_ref.presentation_json` | **APPROVED** (owner-approved 2026-12-04) | **IMPLEMENTED + VERIFIED** |

---

## D-08-001 — Read-only AI endpoint with optional project context

**Decision**

```text
POST /api/v1/ai-requests
```

with an optional `project_id` in the JSON body.

- `GENERAL` requests supply no `project_id` and read no project state.
- `PROJECT` requests supply a valid project ID and read that project.
- `SIMULATION` requests supply a valid project ID plus a `test_id`.

The endpoint never requires `If-Match` and never mutates state.

**Why**

- `GENERAL` questions (concept explanations, general networking chat) need no
  project, so a project-scoped path forced a placeholder/empty project and leaked
  the "no project" case.
- The unified endpoint keeps task dispatch in the body (D-08-002).
- A project ID for context-dependent scopes provides a deterministic existence
  check and an ETag.

**Owner decisions now requiring confirmation**

- D-08-001 shape: `POST /api/v1/ai-requests` + optional `project_id` (selected
  2026-12-03 after reconciliation and **owner-confirmed 2026-12-04**); the
  revised direction is now approved and implemented. A-08-001 is therefore
  **SUPERSEDED** by the revised decision (see approval register).

**Confirm**

Final TASK-08 sign-off before Unity binds its client.

---

## D-08-015 — Conversation structure validation

**Decision**

Conversation turns are validated in the contract (start with a `user` turn,
alternate strictly) in addition to the 8-turn accept bound and 4-turn use bound.

**Why**

- A chat history that does not start with a user turn or that repeats a role is
  not a valid conversational shape.

**Confirm**

Owner approval as part of the A-08-006 conversation-policy decision.

---

## D-08-016 — Historical presentation metadata on snapshots

**Decision**

Add a nullable `presentation_json` JSONB column to `snapshot_ref` that stores
immutable, per-snapshot presentation metadata captured at snapshot time, holding
user-visible device display names keyed by stable device ID.

```json
{
  "schema_version": "1.0.0",
  "devices": {
    "<device_uuid>": {
      "display_name": "Main-Office-PC"
    }
  }
}
```

**Why**

- The TASK-04 behavioural projection serialised into `snapshot.canonical_json`
  excludes user display names (they are presentation-only), so historical
  user-visible names could not be recovered after a rename without an additive
  presentation layer.

**Safeguards**

- Captured during `capture_snapshot` from the same locked project document and
  transaction used for the snapshot.
- Presentation metadata is immutable after capture (database-level guard plus
  application behaviour); legacy snapshots keep `NULL`.
- Display names are excluded from the behavioural canonical digest and replay
  inputs; behavioural contracts (TASK-04/05) are unchanged.
- AI context resolves presentation names first and falls back to the frozen
  generated label (`kind` + `device_sequence`) for legacy snapshots.
- Historical names are never reconstructed from the current project document.

**Owner decision**

Approved by the owner on 2026-12-04. **Implementation status**: IMPLEMENTED and
verified (full gate **663 passed**; see
[`VERIFICATION-06.md`](VERIFICATION-06.md)).

---

## D-08-002 — One unified request endpoint

**Decision**

Use one endpoint with `task_type` in the body instead of four endpoints.

**Why**

- All four task families share the same contract, grounding, privacy, and
  unavailability semantics.
- One endpoint avoids duplicating validation and error mapping.
- The task type is explicit and testable.

**Alternative rejected**

Separate endpoints (`/ai/troubleshooting`, `/ai/practice`, ...) would duplicate
the contract and make cross-task invariants harder to enforce.

**Confirm**

Confirm before Unity binds its client.

---

## D-08-003 — Explicit context scope, not automatic classification

**Decision**

`AIRequest.context_scope` is required. The backend validates it against the task
family. No model or heuristic classifies the question.

**Why**

- BR-008 explicitly leaves "explicit user toggle vs. automatic classification"
  open.
- An explicit field is deterministic, auditable, and consistent with the
  requirement that the backend controls context.
- It avoids sending project data to a classifier or model that does not need it.

**Behaviour**

- `CONCEPT_EXPLANATION` must be `GENERAL`.
- `PRACTICE_GENERATION` must be `PROJECT`.
- `TROUBLESHOOTING` must be `SIMULATION` and requires `test_id`.
- `NETWORKING_CHAT` may be `GENERAL` or `PROJECT`; `SIMULATION` requires
  `test_id`.

**Confirm**

This resolves a BR-008 open item by design choice. The owner may instead choose
an automatic classifier later; that would require a contract revision.

---

## D-08-004 — Gateway-attached grounding

**Decision**

`AIResponse.grounding` is built only by the backend from `AIContext`. The runtime
output model has no grounding fields.

**Why**

- BR-009 forbids the AI from determining the deterministic result.
- NFR-005 requires context synchronization.
- Structurally removing the fields is stronger than instructing a model not to
  use them.

**Enforcement**

`build_grounding(context)` → `validate_response(response, request, context)`.
Any mismatch becomes `UNAVAILABLE`.

---

## D-08-005 — `UNAVAILABLE` is HTTP 200

**Decision**

`REFUSED` and `UNAVAILABLE` AI outcomes return HTTP `200` with `status` in the
response body. Invalid requests and missing resources keep their existing HTTP
error statuses.

**Why**

- FR-046 defines AI unavailability as an expected system condition.
- The simulation result is valid and must remain consumable.
- HTTP `503` would conflate "AI runtime unavailable" with "backend unavailable"
  and may cause clients to discard the authoritative result.

**Confirm**

Confirm the Unity error-handling contract. If Unity expects non-2xx for AI
failure, the mapping must be changed without altering the body contract.

---

## D-08-006 — Deterministic template runtime

**Decision**

Ship `DeterministicTemplateRuntime` behind the `InferenceRuntime` protocol. It
answers troubleshooting from recorded evidence and generates practice questions
from current project facts. General chat/concept requests return `REFUSED` with
`MODEL_NOT_SELECTED`.

**Why**

- TASK-08 is a contract/context/policy task; model selection belongs to TASK-09.
- A template proves the full pipeline without inventing a model or external API.
- It cannot hallucinate topology facts because it only formats supplied fields.

**Limits**

This is not a language model and not a tutoring experience. It is an honest
placeholder and is labelled as such in `notice`.

---

## D-08-007 — Conversation budget

**Decision**

Accept at most 8 turns, each at most 2,000 characters, validated for shape
(first turn user, strict alternation), and pass at most the last 4 to the
runtime. Conversation is client-supplied and not persisted.

**Why**

- The architecture says conversation selection/retention is TBD.
- A fixed budget bounds prompt size and privacy exposure.
- Using the most recent turns is the least surprising deterministic policy.

**Confirm**

Owner/TASK-09 may change the budget when the model context window is known.

---

## D-08-008 — No retrieval in TASK-08

**Decision**

`AIContext.retrieval_status` is fixed to `NOT_CONFIGURED`. No embeddings, vector
store, corpus, or reranker is added.

**Why**

- The architecture marks the local knowledge corpus and maintenance policy TBD.
- TASK-08's scope is context selection policy, not RAG feasibility.
- Adding retrieval would require a separate approved design.

---

## D-08-009 — Reject oversized project context

**Decision**

If a project exceeds the configured AI-context limits, return
`422 VALIDATION_ERROR` instead of truncating.

**Why**

- Silent truncation would produce incomplete topology facts and violate NFR-005.
- An explicit error is auditable and prevents the model from reasoning over an
  incomplete network.

**Limits**

30 devices, 180 interfaces, 50 connections, 200 static routes. These are
generous for the current V1 limits and can be adjusted if the product limits
differ.

---

## D-08-010 — Frozen schema snapshots

**Decision**

Publish `ai-request-v1.schema.json` and `ai-response-v1.schema.json` and test
them against the Pydantic models.

**Why**

- TASK-08 requires versioned request/response schemas.
- A committed snapshot gives Unity and reviewers a stable artifact.
- A drift test prevents accidental contract changes.

---

## D-08-011 — Commit the read transaction before inference

**Decision**

The endpoint calls `session.commit()` after building the detached `AIContext`
and before invoking the runtime.

**Why**

- `project_document` takes a shared lock for consistency.
- A future local model may be slow.
- The context is a fully detached Pydantic model.
- No write occurs, so commit only releases the lock.

---

## D-08-012 — Minimal response-safety checks

**Decision**

Reject a generated response if it:

- claims the AI mutated topology;
- directly contradicts the recorded aggregate outcome;
- references facts outside the supplied project context.

**Why**

- BR-009 requires that AI not modify state or determine results.
- The template is safe by construction, but TASK-09's model will not be.
- The checks are a small, documented guardrail, not a claim of complete safety.

**Limits**

Regex phrase checks cannot catch every paraphrase. TASK-09 must add model
evaluation and may replace or strengthen these checks.

---

## Open decisions not made here

- Model/runtime selection, quantization, and hardware profile (TASK-09).
- RAG/embedding feasibility (TASK-09+).
- Streaming and token limits (TASK-09+).
- Authentication/rate limiting for inference (TASK-09+).
- Unity UI and diagnostic presentation (outside this repository).
- Retention of AI conversations, if any (not implemented).
