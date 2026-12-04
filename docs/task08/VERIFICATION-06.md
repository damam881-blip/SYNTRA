# VERIFICATION-06 — TASK-08 Test Evidence

| Field | Value |
|---|---|
| Date | 2026-12-04 (M5 hardening branch full verification) |
| Command | ` .\scripts\check.ps1 ` (Windows full quality gate) |
| Result | **All quality checks passed — 666 passed** |
| Ruff | `All checks passed!` |
| Ruff format | `189 files already formatted` |
| Duration | 128.78 s |
| Suites | 666 passed total; two additional M5 hardening unit tests passed over the 664-test baseline |
| Owner sign-off | 2026-12-04 (confirmed by owner — TASK-08 COMPLETE) |

## 1. Full-suite result

```text
[1/3] Ruff linting
All checks passed!

[2/3] Ruff formatting
189 files already formatted

[3/3] Pytest
666 passed in 128.78s (0:02:08)

All quality checks passed.
```

The full gate was run locally on Windows with Python 3.12 using
` .\scripts\check.ps1 `. The 666 passing tests include the two M5 closure
hardening unit tests added on `feature/m5-closure-hardening`.

### Breakdown

| Suite | Count | Change |
|---|---|---|
| Unit | 526 | 524-test TASK-08 baseline plus the two M5 hardening unit tests |
| Integration (PostgreSQL) | 122 | TASK-08 AI endpoint coverage added to the 98 baseline |
| Reference contract | 18 | unchanged |
| **Total** | **666** | |

Baseline before TASK-08 was 599 passed (483 unit, 98 integration, 18 contract).

> Historical note: the first TASK-08 verification recorded **639 passed**
> (513 unit, 108 integration, 18 contract); the final reconciliation re-run of
> **2026-12-03** recorded **652 passed**, the live-topology freshness regression
> pass brought the run to **656 passed**, and the owner-approved historical
> presentation change added seven tests for a final **663 passed** on
> **2026-12-04**, and the incremental 0001→0002 migration test added one more
> integration test for **664 passed**.

## 2. New TASK-08 tests

### Unit — `tests/unit/ai/`

| File | Tests | Coverage |
|---|---|---|
| `test_contracts.py` | 12 | Version, task/scope pairing, optional/general project rules, unknown-field rejection, conversation bounds, status enum, conversation structure |
| `test_intent.py` | 4 | Project vs simulation routing, general no-context, last-four conversation selection |
| `test_gateway.py` | 12 | Previous Gateway coverage plus typed timeout mapping and current-question untrusted-content boundary |
| `test_contract_snapshot.py` | 2 | Request and response JSON Schema snapshots match Pydantic models |
| `test_examples.py` | 7 | All documented request/response examples validate (including new `request-general.json`) |
| `test_context_labels.py` | 3 | Presentation metadata wins, legacy generated-label fallback, snapshot-only device coverage |

### Route surface — `tests/unit/test_api_routes.py`, `tests/unit/test_openapi_snapshot.py`

The AI route moved to `POST /api/v1/ai-requests` (optional `project_id`); the
OpenAPI snapshot was regenerated and the mount tests pass.

### Integration — `tests/integration/db/test_api_ai.py`

| Test | Behaviour verified |
|---|---|
| `test_troubleshooting_returns_grounded_failure_evidence` | Real failed Ping → `OK`, `FAILURE`, snapshot/test IDs match, diagnostics are a subset of recorded primaries, warnings match |
| `test_successful_ping_troubleshooting_does_not_invent_failures` | Real successful Ping → `SUCCESS`, no diagnostics, no failure steps |
| `test_stale_evidence_is_reported_after_a_later_mutation` | Later topology change → `STALE`, outcome unchanged, user notice references revisions |
| `test_practice_generation_uses_current_project_context` | `PROJECT` scope, `CURRENT`, bounded grounded questions |
| `test_general_concept_explanation_does_not_require_a_project` | `GENERAL`, no `ETag`, no project provenance, `NOT_APPLICABLE`, `external_api = false` |
| `test_unknown_test_id_returns_not_found` | `404 NOT_FOUND` |
| `test_unknown_project_returns_not_found` | `404 NOT_FOUND` |
| `test_ping_result_from_another_project_is_not_exposed` | Cross-project isolation → `404 NOT_FOUND` |
| `test_ai_request_does_not_require_if_match_or_mutate_project` | No `If-Match`; ETag and project document unchanged |
| `test_invalid_task_scope_pairing_is_rejected` | `422 VALIDATION_ERROR` |
| `test_general_scope_rejects_project_id` | `422 VALIDATION_ERROR` |
| `test_project_scope_requires_project_id` | `422 VALIDATION_ERROR` |
| `test_simulation_scope_requires_project_and_test_id` | `422 VALIDATION_ERROR` |
| `test_conversation_is_bounded_and_structured` | Nine turns rejected, non-user-first rejected, valid six-turn request accepted |
| `test_simulation_context_uses_frozen_labels_after_rename_and_device_add` | F-01 fix: rename + added device leave frozen labels/topology intact |
| `test_project_freshness_after_save_uses_latest_topology` | After V1→V2 successful save, `PROJECT` AI context resolves V2 (practice context contains renamed device; no stale V1 reuse) |
| `test_new_ping_after_topology_update_uses_updated_snapshot` | New Ping after V2 save resolves to the newer snapshot (`CURRENT`, newer base revision) |
| `test_historical_ping_after_topology_update_keeps_original_snapshot` | Historical Ping keeps its original snapshot (`STALE`) after V2 exists |
| `test_simulation_context_failure_modes_are_clear_without_substitution` | Missing test → `404 NOT_FOUND`; cross-project result → `404 NOT_FOUND`; corrupted snapshot digest → `500 INTERNAL_ERROR` (no substitution) |
| `test_historical_presentation_names_resolve_after_rename` | After rename→ping→rename, AI context resolves the historical presentation name (`Main-Office-PC`) and not the later rename or a generated fallback |
| `test_snapshot_capture_preserves_display_names` | Snapshot capture stores per-snapshot presentation metadata with original display names; later rename/add does not mutate it |

The integration suite requires the optional `testing` extra (`pgserver`) and
starts an ephemeral PostgreSQL instance; it is skipped automatically when the
extra is absent.

The full 2026-12-04 hardening-branch run reported 666 passing tests. The suite
breakdown is 526 unit, 122 PostgreSQL integration and 18 reference tests (the
unit total is the 524 baseline plus the two new Gateway tests).

## 3. Targeted runs

```text
python -m pytest tests/unit/ai -q
40 passed

python -m pytest tests/unit/ai/test_gateway.py -q
11 passed in 0.65s

python -m pytest tests/integration/db/test_snapshot_presentation.py -q
3 passed

python -m pytest tests/integration/db/test_api_ai.py -q
20 passed

python -m pytest tests/unit/test_api_routes.py tests/unit/test_openapi_snapshot.py -q
10 passed

python -m pytest tests/integration/db/test_migration_incremental.py -q
1 passed
```

## 4. Contract artifacts

| Artifact | Check |
|---|---|
| `docs/task08/ai-request-v1.schema.json` | Equals `AIRequest.model_json_schema()` |
| `docs/task08/ai-response-v1.schema.json` | Equals `AIResponse.model_json_schema()` |
| `docs/task07/openapi-v1.json` | Regenerated; `test_openapi_snapshot_matches_application` passes |

Mounted `/api/v1` operation count increased from 29 to 30.

## 5. Behavioural evidence

- A failed real Ping produces a grounded explanation whose aggregate outcome and
  diagnostic codes exactly match the stored TASK-05 result.
- A successful real Ping does not produce invented failure steps.
- A later topology mutation flips freshness to `STALE` without changing the
  recorded outcome.
- A Ping result from another project returns `404`.
- The AI endpoint does not require `If-Match` and leaves the project document and
  ETag unchanged.
- General concept requests before TASK-09 return a structured refusal with
  `external_api = false`.
- No external network call exists in the runtime or Gateway.
- Historical device display names are resolved from the snapshot's captured
  `presentation_json` (owner-approved 2026-12-04); legacy snapshots fall back
  to frozen generated labels, and presentation metadata never affects the
  behavioural digest or replay input.

### Live topology freshness (final reconciliation, 2026-12-04)

- `test_project_freshness_after_save_uses_latest_topology` — after a V1→V2 save
  (rename + add), the `PROJECT`-scoped AI context contains V2 and no stale V1
  device name.
- `test_new_ping_after_topology_update_uses_updated_snapshot` — the Ping executed
  after the V2 save resolves to a snapshot with a newer base simulation revision
  and freshness `CURRENT`.
- `test_historical_ping_after_topology_update_keeps_original_snapshot` — the
  older Ping keeps its original snapshot and reports `STALE` after V2 exists.
- `test_simulation_context_failure_modes_are_clear_without_substitution` — missing
  and cross-project simulation references return `404`; a corrupted snapshot
  digest returns `500 INTERNAL_ERROR` with no fallback substitution.

The Simulation Engine remains the sole authority for outcomes; AI explanations
are derived from the associated snapshot and validated against it.

## 6. M5 closure hardening added after the 664-test baseline

The M5 closure-hardening branch adds two unit tests:

- `test_runtime_timeout_becomes_structured_unavailable`: a runtime that raises
  the typed `RuntimeTimeoutError` is mapped to `UNAVAILABLE` /
  `RUNTIME_TIMEOUT`, and the backend-derived Ping grounding is preserved.
- `test_current_question_is_separate_untrusted_content_not_system_instruction`:
  a prompt containing instructions to override system rules, fabricate Ping
  success, expose protected data and mutate topology stays in the user-question
  field; the system instruction packet labels it untrusted.

**Execution status — PASSED (2026-12-04):** the M5 hardening branch was tested
locally with ` .\scripts\check.ps1 `. Ruff linting passed, Ruff formatting
reported 189 files already formatted, and the full test suite reported **666
passed in 128.78s**. The focused Gateway run reported **11 passed in 0.65s**.
The full-suite count includes both tests listed above; 664 is retained only as
the historical pre-hardening baseline.

**Timeout limitation:** this test verifies the typed timeout signal and Gateway
envelope, not wall-clock enforcement or cancellation. A concrete TASK-09 runtime
must enforce the configured deadline and stop/cancel work where supported.

**Prompt-injection limitation:** this test verifies the contract boundary only.
It does not measure a real model's resistance to adversarial prompt injection;
that evaluation remains in TASK-09.

## 7. Known test limitations

- The deterministic template is not a language model; tests cover formatting and
  grounding, not model quality or hallucination rates.
- Regex contradiction checks cover documented phrases, not every paraphrase.
- No load/performance test exists because no model or large payload runtime is
  present yet.
- No adversarial prompt-injection corpus exists yet; that belongs to TASK-09.

## 8. Owner decision update — 2026-12-04

The Project Owner selected **C — Multi-user from the start**. The accepted
architecture is recorded in
`docs/task08/ADR-08-017_multi-user-auth-and-project-ownership.md`.

This decision update is documentation only. It does not add authentication,
user records, refresh sessions, project ownership, or route authorization, and
it does not add tests to the 666-test result above. The authentication and
cross-user isolation implementation must be verified in a separate run before
M5 authorization can pass.

Unity API-consumer review and client smoke tests are explicitly **DEFERRED
until Unity integration begins**. They are not reported as completed and are
not a blocker for the backend-only M5 closure gate.
