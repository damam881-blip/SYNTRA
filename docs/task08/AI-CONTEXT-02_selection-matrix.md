# AI-CONTEXT-02 — Context Selection Matrix

| Field | Value |
|---|---|
| Implementation | `app/modules/ai/context.py`, `app/modules/ai/intent.py` |
| Authority | BR-008, NFR-005, FR-039, FR-045 |
| Mutation behaviour | Read-only; never writes project or simulation state |

## 1. Selection principle

Context is selected from the request, not guessed by a model. The client sends
an explicit `context_scope`; the contract validates it against the task family.
This closes the BR-008 open item ("explicit user toggle vs. automatic
classification") with the deterministic, auditable toggle option. It can be
revisited when Unity defines the UX.

The Context Builder reads each source at one committed revision:

- project configuration through `project_document(..., consistent_read=True)`;
- simulation evidence through the stored immutable `PingTestResult` and its
  `SnapshotRef`;
- the project row for revision comparison and existence checks.

The transaction is committed before the runtime is called, so a slow TASK-09
model can never hold a shared lock.

## 2. Task/scope matrix

| Task | `GENERAL` | `PROJECT` | `SIMULATION` |
|---|---|---|---|
| `TROUBLESHOOTING` | Rejected (`422`) | Rejected (`422`) | Allowed; `test_id` required |
| `NETWORKING_CHAT` | Allowed; no context | Allowed; current project | Allowed; `test_id` required |
| `CONCEPT_EXPLANATION` | Allowed; no context | Rejected (`422`) | Rejected (`422`) |
| `PRACTICE_GENERATION` | Rejected (`422`) | Allowed; current project | Rejected (`422`) |

## 3. What each scope receives

| Data | `GENERAL` | `PROJECT` | `SIMULATION` |
|---|---|---|---|
| Project ID | No | Yes | Yes |
| Current `state_revision` / `simulation_revision` | No | Yes | Yes |
| Current device/interface/connection/route configuration | No | Yes | **No** |
| Stored Ping aggregate outcome | No | No | Yes |
| Ping statistics and per-request path status | No | No | Yes |
| Recorded primary diagnostics | No | No | Yes |
| Recorded derived warning codes | No | No | Yes |
| Frozen snapshot configuration | No | No | Yes |
| Cosmetic device labels | No | No | Yes (frozen presentation labels; generated fallback for legacy snapshots) |
| Conversation turns | Yes | Yes | Yes |
| Retrieval / embeddings | No | No | No (`NOT_CONFIGURED`) |

`SIMULATION` deliberately excludes current project configuration so that a
device label can never be mistaken for the configuration that produced the
stored result. Device labels are resolved only from the frozen snapshot:
`presentation_json` display names captured at snapshot time win, and legacy
snapshots fall back to the frozen generated label from `kind` + `device_sequence`.
Current project display names are never consulted, so a later rename or a newly
added device cannot leak into historical evidence.

`PROJECT` deliberately excludes simulation evidence so that practice questions
and project chat cannot imply a network result.

`GENERAL` never supplies a project, revision, configuration, or simulation
evidence, and the Context Builder returns without touching any of those sources.

## 4. Simulation evidence fields

`SimulationEvidenceContext` exposes:

- `test_id`, source/destination device IDs;
- snapshot ID, base state/simulation revisions, schema version, digest;
- current project state/simulation revisions and computed freshness;
- aggregate outcome and execution/observation status;
- planned/started/sent/received/lost counts, loss percentage, RTT fields;
- per-request sequence, outcome, forward/return path status, RTT, primary
  diagnostic ID;
- primary diagnostics with code, classification, direction, request sequence,
  detected device/interface, evidence completeness;
- deduplicated warning codes;
- device labels resolved from the frozen snapshot (presentation metadata
  captured at snapshot time, falling back to the frozen generated label; see
  F-01 fix below);
- the frozen configuration projection.

All values are copied from the stored TASK-05 result or the snapshot. Nothing is
recomputed from the current topology.

## 4.1 Frozen device labels (F-01 fix, extended with presentation metadata)

The TASK-04 behavioural projection serialised into `snapshot.canonical_json`
does not carry user display names, so the Context Builder derives a stable,
frozen label from the snapshot's frozen `kind` and `device_sequence` (for
example `PC-1`).

On 2026-12-04 the owner approved capturing historical presentation metadata:
`capture_snapshot` now stores a nullable `presentation_json` on the snapshot
with the user-visible display names observed at capture time. The Context
Builder resolves labels in this priority:

1. `snapshot.presentation_json.devices[device_id].display_name`, when present;
2. the frozen generated label `kind + device_sequence`, for legacy snapshots
   with NULL `presentation_json`.

The label is presentation-only and can never reflect a later rename or a device
added after the snapshot was captured.

The F-01 regression tests (`test_simulation_context_uses_frozen_labels_after_rename_and_device_add`
and `test_historical_presentation_names_resolve_after_rename`) verify that a
device rename plus a newly added device do not alter the frozen labels exposed
to the AI Gateway, and that historical names resolve correctly by stable device
identity.

## 5. Freshness computation

```text
CURRENT  when snapshot.base_simulation_revision == project.simulation_revision
STALE    otherwise
```

`state_revision` alone never changes freshness; only simulation-impacting
changes advance `simulation_revision`.

For `PROJECT`, freshness is `CURRENT` because the project document is read at
one committed revision. For `GENERAL`, freshness is `NOT_APPLICABLE`.

## 6. Sizing limits

| Item | Limit | Enforcement |
|---|---|---|
| Question | 4,000 characters | Request schema |
| Conversation turns supplied | 8 | Request schema |
| Conversation turns selected | 4 (most recent) | `intent.route_request` |
| Conversation turn | 2,000 characters | Request schema |
| Project devices | 30 | Context builder |
| Project interfaces | 180 | Context builder |
| Project connections | 50 | Context builder |
| Static routes | 200 | Context builder |
| Ping requests in evidence | 4 | Contract (matches TASK-05) |
| Primary diagnostics | 8 | Contract |
| Troubleshooting steps | 10 | Contract |
| Practice questions | 10 | Contract |

Exceeding a project-context limit is a `422 VALIDATION_ERROR` rather than silent
truncation, because truncating topology facts would violate NFR-005.

## 7. Conversation selection

The Gateway uses at most the last four of the up to eight supplied turns. This
is a deterministic privacy/size budget. It does not retrieve server-side
history: the client supplies prior turns, and the backend does not persist AI
conversations in TASK-08.

## 8. Failure behavior

| Situation | Result |
|---|---|
| Project does not exist | `404 NOT_FOUND` |
| Ping result does not exist | `404 NOT_FOUND` |
| Ping result belongs to another project | `404 NOT_FOUND` |
| Snapshot referenced by the result is missing/invalid | `500 INTERNAL_ERROR` |
| Stored result identity or snapshot reference inconsistent | `500 INTERNAL_ERROR` |
| Project context exceeds a size limit | `422 VALIDATION_ERROR` |
| Task/scope pairing invalid | `422 VALIDATION_ERROR` |

No AI decision changes these mappings.
