# GAPS-07 — Specification Gaps, Conflicts and Approvals Needed

| Field | Value |
|---|---|
| Status | Complete — IMPLEMENTED, DOCUMENTED, AND VERIFIED (owner sign-off 2026-12-04) |
| Date | 2026-12-04 |

## 1. Missing standalone TASK-08 specification

No file named or identifiable as an official TASK-08 specification was present:

- in `E:\SYNTRA\network-simulator-backend`;
- in `E:\SYNTRA\Keep Up\` (master handoff and sequential task breakdown);
- among the extracted DOCX/TXT artifacts used for the requirements review.

The implementation therefore used:

1. approved functional requirements FR-039–FR-046;
2. business rules BR-008, BR-009, BR-010;
3. NFR-005 and NFR-008;
4. architecture §3.3;
5. the TASK-08 package description in
   `Sequential_Team_Tasks_Breakdown.md`.

**Risk:** schema names, endpoint path, exact status/code vocabulary, and
retention rules may differ from an official TASK-08 document that was not
available.

**Needed:** the owner should supply the official TASK-08 specification or
confirm the decisions in
[`DECISIONS-04_register.md`](DECISIONS-04_register.md).

## 2. Requirement-level open items

| Item | Source | Current handling | Needed |
|---|---|---|---|
| Distinguishing context-based vs general chat | BR-008 open item | Explicit `context_scope` field | Confirm explicit selector UX; automatic classification would be a contract change |
| AI error categories, timeouts, fallback | FR-046 | `UNAVAILABLE` with reason codes; no timeout path in template runtime | Define categories when the local runtime exists |
| Conversation retention/selection | Architecture §3.3 | Client-supplied; last 4 of 8 used; nothing persisted | Define retention if server-side history is added |
| Local knowledge corpus and maintenance | Architecture §3.3 | `retrieval_status = NOT_CONFIGURED` | TASK-09+ RAG feasibility |
| Local runtime security controls | NFR-008 | No external API/key; no local model yet | Specify model file access, sandboxing, resource limits, endpoint protection |
| Local inference hardware profile | Handoff vs. supplied context | Not selected in TASK-08 | Resolve before TASK-09 |
| Cloud/GPU strategy | Handoff vs. supplied context | Not used in TASK-08 | Resolve before TASK-09 |

## 3. Conflict A — hardware profile

- The supplied architecture-context material describes a Dell G15 with an
  RTX 3050 (4 GB VRAM).
- The current master handoff describes a Dell Latitude 5580, 8 GB RAM, no
  dedicated GPU, and a CPU-first direction.
- Revision H4 resolves the conflict operationally: the Dell Latitude 5580 is the
  recorded general/backend development machine, while the verified AI local
  evaluation/fallback target is the Dell G15 5520 (RTX 3050, 4 GB VRAM, 16 GB
  RAM). The local fallback must be benchmarked on the actual G15 target.

This does not affect the TASK-08 contract, context policy, or template runtime.
It directly affects model selection and feasibility in TASK-09.

**Status:** resolved into two distinct machines for TASK-08/09 planning; no
further owner action needed for TASK-08 documentation, TASK-09 must confirm the
benchmark before a Local fallback claim.

## 4. Conflict B — cloud/GPU strategy

- The supplied context describes Kaggle/Colab plus RunPod as a
  cloud-primary direction.
- The current handoff says CPU-first local runtime with no external APIs, and
  paid cloud only after a readiness gate.

Revision H4 supersedes the stale wording: the approved AI direction is now
Cloud-primary after validation, with a self-hosted Local AI as Fallback, paid
Cloud deployment gated by successful Kaggle/Colab validation and successful
Local fallback tests. The implemented TASK-08 path uses no cloud service, no
external API, and no GPU; it is compatible with the H4 direction and does not
approve the cloud deployment.

**Status:** strategic direction updated on GitHub main (H4, 3 December 2026);
TASK-08 implementation does not close the readiness gate and must not be read as
approving Cloud activation. TASK-09/10 own the gate.

## 5. Conflict C — AI scope vs. simulation authority

No contradiction was found in the approved requirements: FR-040/BR-009 make the
Simulation Engine authoritative, and TASK-08 enforces that by constructing
grounding outside the runtime.

The only risk is future model behaviour, not the current contract.

## 6. Approvals requested

| ID | Approval | Why it matters |
|---|---|---|
| A-08-001 | Endpoint shape `POST /api/v1/ai-requests` with optional `project_id` | Unity client binding. **Updated 2026-12-03**: the shape selected during TASK-08 implementation is a flat AI endpoint with optional project context; the previous project-path shape was replaced. Owner confirmed the revised direction on **2026-12-04**; the original A-08-001 decision is **SUPERSEDED**. Owner must still confirm before Unity integration. |
| A-08-002 | Unified endpoint with `task_type` | Client and API stability |
| A-08-003 | Explicit `context_scope` instead of automatic classification | Resolves BR-008 open item |
| A-08-004 | `REFUSED`/`UNAVAILABLE` as HTTP `200` structured outcomes | Client error handling |
| A-08-005 | Deterministic template runtime as the TASK-08 deliverable | Confirms no model selection was expected now |
| A-08-006 | Conversation budget (8 accepted / 4 used, no persistence, structure-validated) | Privacy and prompt-size policy |
| A-08-007 | Context limits and reject-not-truncate behaviour | NFR-005 integrity |
| A-08-008 | Frozen JSON Schema snapshots and contract version `1.0.0` | Versioning policy |
| A-08-009 | Minimal response-safety checks as an interim guardrail | Sets expectations before TASK-09 evaluation |
| A-08-010 | General-scope-no-project policy and frozen device labels (F-01 fix) | Context privacy and historical-evidence integrity. Extended 2026-12-04 with owner-approved historical presentation metadata capture (D-08-016) | **APPROVED** — owner sign-off 2026-12-04 |

Final owner sign-off was confirmed on **2026-12-04**: TASK-08 is **COMPLETE —
IMPLEMENTED, DOCUMENTED, AND VERIFIED**. The explicitly approved decisions are
marked **APPROVED** and their implementations **IMPLEMENTED + VERIFIED** in
[`DECISIONS-04_register.md`](DECISIONS-04_register.md). TASK-09 and TASK-10 remain
out of scope and must not be marked complete by this sign-off.

## 7. Updated decisions from the 2026-12-03 / 2026-12-04 reconciliation

- D-08-001 was revised during implementation: the endpoint is
  `POST /api/v1/ai-requests` and `project_id` is optional in the body
  (`DECISIONS-04_register.md`). The revised shape was owner-confirmed on
  2026-12-04; A-08-001 is superseded by that revised decision.
- D-08-014: simulation device labels are derived from the frozen snapshot.
  The TASK-04 behavioural projection does not include display names, so the
  stable frozen label uses kind + frozen device sequence. On 2026-12-04 the owner
  approved capturing historical presentation metadata (D-08-016); the Context
  Builder now prefers `snapshot.presentation_json` display names and falls back
  to the frozen generated label for legacy snapshots.
- D-08-015: conversation shape validation (first turn `user`, alternating roles).
- D-08-016 (owner-approved 2026-12-04): historical presentation metadata via an
  additive nullable `snapshot_ref.presentation_json` JSONB column, captured at
  snapshot time, excluded from the behavioural digest/replay inputs, immutable
  after capture, legacy-NULL fallback to generated labels, untrusted-data rules
  for AI context.

## 8. Explicitly deferred

- Model/runtime selection and benchmarking.
- RAG, embeddings, vector database, reranking.
- Fine-tuning or training.
- Streaming responses and token accounting.
- Paid cloud GPU or hosted inference.
- Unity UI integration.
- Authentication and rate limiting for inference.
- Conversation persistence and retention.
- Evaluation datasets and red-team testing.

## 9. Readiness-gate position

TASK-08 is complete at the contract/context/policy level:

- versioned request/response contract;
- read-only context builder;
- deterministic routing;
- model-agnostic instruction boundary;
- grounded response validation;
- no external AI API;
- tests and documentation.

The overall AI readiness gate is **not** closed, because no local model has been
selected, benchmarked, or security-reviewed. That is TASK-09 work and requires
the owner decisions above.

As of the 2026-12-04 final reconciliation, live topology freshness was
re-verified with the additional regression tests listed in
[`VERIFICATION-06.md`](VERIFICATION-06.md): `PROJECT` requests resolve the latest
committed topology after a successful save, new Simulations pin the updated
snapshot, historical results keep their original snapshot, and missing/invalid/
unauthorized simulation contexts fail without substitution.

As of 2026-12-04, the owner-approved historical presentation metadata change
(D-08-016) was implemented and verified on top of that evidence: snapshots now
carry captured display names, AI context prefers them, legacy snapshots fall back
to generated labels, and the behavioural digest/replay inputs are unchanged. This
is an additive, backward-compatible persistence-layer change; it does not
invalidate the previously passing TASK-08 evidence.
