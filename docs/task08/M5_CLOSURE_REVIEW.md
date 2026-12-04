# M5 Closure Review — AI Functional Contracts & Context Foundation

| Field | Value |
|---|---|
| Milestone | M5 — AI Functional Contracts & Context Foundation |
| Review date | 2026-12-04 |
| Implementation baseline | TASK-08, PR #15, merged to `main` |
| Core gate | **IMPLEMENTED — CORE GATE PASSED** |
| Final milestone acceptance | **OPEN — MULTI-USER AUTHORIZATION IMPLEMENTATION / AI OWNER REVIEW** |
| Model selected | No |
| External hosted AI API | None |

## 1. Closure decision

M5's backend contract-and-context foundation is implemented by TASK-08. It is not appropriate to restart M5 or duplicate TASK-08. The core gate is evidenced by versioned request/response schemas, deterministic task/scope dispatch, read-only context assembly, freshness/provenance, bounded conversation handling, response grounding, and PostgreSQL integration tests.

Final M5 acceptance remains open because the selected multi-user model requires backend authentication and owner-scoped authorization that are not implemented yet, and the AI Owner review of the interim prompt/timeout contracts is still to be recorded. The Project Owner's decision C is recorded in `ADR-08-017_multi-user-auth-and-project-ownership.md`. Unity request/response binding and UI smoke testing are explicitly **DEFERRED until Unity integration begins**; this is not a backend-only M5 blocker. Real model prompt-injection evaluation and hard inference deadline/cancellation remain TASK-09 runtime work.

This status deliberately separates implementation from owner approval. It does not mark TASK-09, TASK-10, Unity integration, or the overall AI readiness gate complete.

## 2. Requirement-to-evidence matrix

| M5 requirement | Current implementation/evidence | Status |
|---|---|---|
| AI Request/Response schemas | `app/modules/ai/contracts.py`; frozen JSON schemas under `docs/task08/`; contract snapshot tests | PASS |
| Troubleshooting / Chat-Tutor / Practice | `AITaskType`: `TROUBLESHOOTING`, `NETWORKING_CHAT`, `CONCEPT_EXPLANATION`, `PRACTICE_GENERATION`; task/scope validation | PASS |
| Context-dependent vs. General | Explicit `context_scope` (`GENERAL`, `PROJECT`, `SIMULATION`) validated by `app/modules/ai/intent.py` | PASS — explicit client declaration, not NLP inference |
| Read-only Simulation Context | Stored Ping result + immutable snapshot, digest/provenance, diagnostics and result identity | PASS |
| Read-only Project Context | Current committed project document at a consistent revision; no simulation evidence mixed in | PASS |
| Conversation Context | Client-supplied only; max 8 accepted, last 4 selected, 2,000 chars per turn; no backend persistence/history lookup | PASS |
| Freshness and revisions | `CURRENT` / `STALE` based on simulation revision; project reads are revision-consistent; historical Ping remains bound to its original snapshot | PASS |
| Authorization/context membership | Existing checks reject unknown/cross-project references; cross-user protection is specified in ADR-08-017 | PARTIAL — multi-user decision accepted; authentication, ownership and cross-user enforcement not yet implemented |
| Prompt boundary | Engine-only authority, no-invention rules, untrusted current question/conversation, runtime output validation for known mutation claims and direct outcome contradictions | PARTIAL — contract boundary is tested; no real model/red-team corpus exists |
| Timeout/refusal/unavailable envelope | `OK`, `REFUSED`, `UNAVAILABLE`; Gateway now maps `RuntimeTimeoutError` to `RUNTIME_TIMEOUT` | PARTIAL — typed timeout path exists; real deadline enforcement belongs to the concrete TASK-09 runtime |
| Mock runtime first / no premature model selection | `DeterministicTemplateRuntime`; no model selection, embeddings, RAG, fine-tuning, Cloud GPU or external hosted AI API | PASS |
| Unity contract consumption | Backend endpoint and OpenAPI contract exist | **DEFERRED** — perform request/response binding and UI smoke tests when Unity integration begins; excluded from backend-only M5 exit gate |

## 3. Explicit design interpretation

### 3.1 Intent is not context scope

The API has two separate dimensions:

- `task_type`: what assistance is requested (Troubleshooting, Networking Chat, Concept Explanation, Practice).
- `context_scope`: what trusted data may be supplied (General, Project, Simulation).

The implementation does not use an NLP classifier to infer either field from the natural-language question. The client declares them; the backend validates the permitted pairings. This is the owner-approved TASK-08 decision D-08-003. Changing to automatic classification requires a separately approved contract/UX change.

### 3.2 Timeout signal vs. real timeout enforcement

The Gateway now catches a typed `RuntimeTimeoutError` and returns a structured `UNAVAILABLE` result with reason `RUNTIME_TIMEOUT`, retaining backend-derived grounding. A concrete runtime must apply its own bounded deadline and stop/cancel inference work where supported. The deterministic template is not a long-running inference system, so this change must not be described as proof of hard wall-clock timeout enforcement.

### 3.3 Prompt-injection boundary vs. model robustness

The current user question and conversation turns are explicitly untrusted data and remain separate from system instructions and authoritative context. Unit tests assert this boundary. Existing validation also rejects its documented set of topology-mutation claims and direct Ping-outcome contradictions. These checks are interim guardrails, not proof of model-level injection resistance. TASK-09 must add an adversarial evaluation set and evaluate the selected model against it.

### 3.4 Authorization boundary

The Project Owner selected **C — Multi-user from the start**. The decision is recorded in `ADR-08-017_multi-user-auth-and-project-ownership.md`: backend-managed accounts, authenticated bearer access, rotating/revocable refresh sessions, server-derived project ownership, owner-scoped reads and writes, and fail-closed cross-user AI context checks. This is an accepted architecture decision, **not evidence that the code is already implemented**. The current branch still has no authenticated user principal or project owner column. M5 authorization remains PARTIAL until the implementation and PostgreSQL cross-user tests pass. Existing ownerless project rows must remain inaccessible until their ownership is assigned through a controlled, auditable procedure.

## 4. Verification evidence and limitations

The historical pre-hardening TASK-08 baseline was 664 passed: 524 unit, 122 PostgreSQL integration, and 18 reference tests, with Ruff clean and 188 files formatted.

The M5 hardening branch adds two unit tests (typed timeout mapping and current-question trust boundary). On 2026-12-04, the owner ran the Windows full quality gate with ` .\scripts\check.ps1 `: Ruff linting passed, Ruff formatting reported 189 files already formatted, and the full suite reported **666 passed in 128.78s**. The focused `tests/unit/ai/test_gateway.py` run reported **11 passed in 0.65s**.

The 666 passing total comprises 526 unit, 122 PostgreSQL integration, and 18 reference tests (the unit count is the 524 baseline plus the two new Gateway tests). This is local verification evidence; no GitHub Actions run was returned for the then-current head. Real PostgreSQL integration cases cover successful and failed Ping explanation, stale evidence, project context, General requests, unknown/cross-project references, digest corruption, no mutation, current topology after save, new Ping snapshot freshness, and preservation of historical Ping snapshots.

The frozen TASK-05 audit baseline records 3 VERIFIED_CONTRACT, 16 PARTIAL_CONTRACT and 21 NOT_EXECUTED among 40 source acceptance cases. Its T5-AC-37 AI-consumer case was originally marked NOT_EXECUTED. TASK-08 now adds real backend evidence-consumption tests, but the frozen `contracts/reference/**` artifacts and audit are not edited by this closure review. Record any later reclassification through the project's controlled traceability process.

## 5. Items still required for final M5 acceptance

| Item | Owner | Required evidence |
|---|---|---|
| Backend full-suite verification on the M5 hardening branch | Backend Owner | **DONE** — targeted Gateway 11 passed; full quality gate 666 passed; Ruff lint and format passed |
| Implement multi-user identity, owner-scoped project access and audit attribution | Backend Owner | Implement ADR-08-017; migrations; protected routes; refresh rotation/revocation; cross-user PostgreSQL regression tests |
| Review prompt boundary and interim phrase validator | AI Owner | Review the TASK-08 instruction boundary and deterministic response validation; real model red-team remains TASK-09 |
| Confirm timeout contract boundary | AI Owner | Accept typed `RUNTIME_TIMEOUT` → structured `UNAVAILABLE`; hard deadline/cancellation is TASK-09 runtime evidence, not a claim of current enforcement |
| Verify Unity request/response binding and visible states for OK / REFUSED / UNAVAILABLE / STALE | Unity Owner + Backend Owner | **DEFERRED until Unity integration begins**; run smoke tests against the v1.0.0 contract then |

M5 backend acceptance can be considered for closure after multi-user authentication/ownership code and cross-user regression tests pass, the AI Owner records acceptance of the TASK-08 prompt/timeout contract boundary, and the 666-test baseline is re-run on the final integrated branch. Unity consumer testing is deferred until Unity integration starts and does not block the backend-only closure decision. Real LLM adversarial evaluation, hard inference deadlines/cancellation, Local fallback, RAG/Embeddings, and Cloud routing remain later milestones/tasks.

## 6. Scope boundary to M6–M8

- M6: Kaggle/Colab model research, benchmark and Local fallback feasibility; no paid Cloud experimentation.
- M7: SYNTRA-controlled Knowledge, Embeddings and RAG evaluation.
- M8 / TASK-10 integration: self-hosted runtime integration and readiness gates; Cloud-primary only after primary-model, RAG/evaluation and Local-fallback evidence passes.

The deterministic Simulation Engine remains the sole authority for network behavior and Ping outcomes. The AI remains a read-only explanation layer and must never modify topology or simulation results.
