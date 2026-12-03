# TASK-08 — AI Requests, Responses & Context Policy

| Field | Value |
|---|---|
| Task | TASK-08 (AI Service contract foundation) |
| Status | **COMPLETE — IMPLEMENTED, DOCUMENTED, AND VERIFIED** (owner sign-off 2026-12-04; final verification: 663 passed, Ruff clean, 186 files formatted) |
| Date | 2026-12-04 |
| Contract version | `1.0.0` |
| Backend scope | `E:\SYNTRA\network-simulator-backend` only |
| Runtime | Deterministic template (`DETERMINISTIC_TEMPLATE`); no model selected |
| External AI API | **None**; `runtime.external_api` is always `false` |
| Simulation authority | Unchanged: the deterministic Simulation Engine remains the only source of network truth |

## 1. Purpose

TASK-08 defines and implements the versioned boundary through which Unity requests
AI assistance and through which the backend returns grounded, safe responses.

The implementation adds:

- a strict, versioned `AIRequest` / `AIResponse` contract;
- a read-only Context Builder that selects project or simulation evidence;
- deterministic task/scope routing with an explicit context selector;
- a model-agnostic instruction packet;
- a replaceable runtime boundary with a deterministic template implementation;
- backend-derived grounding and response-safety validation;
- one read-only HTTP endpoint that serves `GENERAL`, `PROJECT`, and
  `SIMULATION` requests.

It deliberately does **not** select or run a language model, build a retrieval
index, generate embeddings, fine-tune anything, or contact any external AI
service. Those belong to TASK-09 and later. The deterministic template remains
an honest TASK-08 contract/testing runtime, **not** the Local AI fallback
described by the H4 direction.

## 2. Authoritative source basis

No standalone TASK-08 specification document was present in the repository, the
`Keep Up` handoff package, or the extracted DOCX artifacts. The implementation
is therefore based on the approved requirements that explicitly govern AI
behaviour:

| Source | Used for |
|---|---|
| FR-039 | Supply deterministic simulation context to the AI Service |
| FR-040 | Explain a Ping failure only after the Engine determines it |
| FR-041 | Provide guided, evidence-based troubleshooting steps |
| FR-043 | Support networking chat |
| FR-044 | Explain networking concepts |
| FR-045 | Generate practice questions from the current project |
| FR-046 | Handle AI unavailability without changing the simulation result |
| BR-008 | Context-dependent requests use current persisted project/simulation state; general questions need no topology |
| BR-009 | AI must not modify network state or determine the deterministic result |
| BR-010 | Local/project-controlled runtime; no external AI provider API |
| NFR-005 | 100% synchronization between persisted state and supplied AI context |
| NFR-008 | No external AI API key at runtime; local-runtime security controls pending |
| Architecture §3.3 | AI Gateway, Context Builder, Simulation Results, Current Topology, Conversation, Local Knowledge boundaries |
| TASK-08 package description | Request/response schemas, context selection matrix, privacy and freshness policy |

Source gaps and conflicts are recorded in
[`GAPS-07_specification-and-conflicts.md`](GAPS-07_specification-and-conflicts.md).

## 3. Deliverable map

| Deliverable | Location |
|---|---|
| Contract models and invariants | `app/modules/ai/contracts.py` |
| Read-only context assembly | `app/modules/ai/context.py` |
| Deterministic task/scope routing | `app/modules/ai/intent.py` |
| Model-agnostic instruction packet | `app/modules/ai/instructions.py` |
| Replaceable runtime + template | `app/modules/ai/runtime.py` |
| Grounding and safety validation | `app/modules/ai/validation.py` |
| Gateway orchestration | `app/modules/ai/gateway.py` |
| HTTP endpoint | `app/api/v1/ai.py` |
| Contract documentation | [`AI-CONTRACT-01_request-response-v1.md`](AI-CONTRACT-01_request-response-v1.md) |
| Context selection matrix | [`AI-CONTEXT-02_selection-matrix.md`](AI-CONTEXT-02_selection-matrix.md) |
| Privacy and freshness policy | [`AI-PRIVACY-03_privacy-and-freshness.md`](AI-PRIVACY-03_privacy-and-freshness.md) |
| Design decision register | [`DECISIONS-04_register.md`](DECISIONS-04_register.md) |
| Examples | [`examples/`](examples/) and [`EXAMPLES-05.md`](EXAMPLES-05.md) |
| Verification evidence | [`VERIFICATION-06.md`](VERIFICATION-06.md) |
| JSON Schema snapshots | `ai-request-v1.schema.json`, `ai-response-v1.schema.json` |

## 4. Endpoint

```text
POST /api/v1/ai-requests
```

- `project_id` is an optional body field, required for `PROJECT` and
  `SIMULATION`, and forbidden for `GENERAL`.
- Read-only: no `If-Match`, no project mutation, no simulation run.
- Returns the standard `{"data": ..., "meta": ...}` envelope. `PROJECT` and
  `SIMULATION` responses include an `ETag` projecting the current state
  revision; `GENERAL` responses have no `ETag` because no project is read.
- Returns HTTP `200` for `OK`, `REFUSED` and `UNAVAILABLE` AI outcomes.
  AI unavailability is a structured AI result (FR-046), not an HTTP failure.
- Returns the standard error envelope for invalid requests (`422`), unknown
  projects/tests (`404`), and internal inconsistency (`500`).

## 5. Non-goals in this task

- Choosing a model, tokenizer, quantization, GPU/CPU profile, or serving stack.
- RAG, embeddings, vector storage, reranking, or knowledge-corpus maintenance.
- Streaming responses, token accounting, prompt caching, or model telemetry.
- Unity UI work (outside this repository).
- Any external hosted AI API, cloud GPU, paid inference endpoint, or API key.
- Mutating topology, configuration, revisions, or simulation results.

## 6. Result

The endpoint and contract are implemented, documented, and covered by unit,
contract-snapshot, example, and PostgreSQL integration tests. See
[`VERIFICATION-06.md`](VERIFICATION-06.md) for exact commands and results.

**Owner sign-off (2026-12-04): APPROVED AND VERIFIED.** TASK-08 is **COMPLETE —
IMPLEMENTED, DOCUMENTED, AND VERIFIED** (final verification: 663 passed, Ruff
clean, 186 files formatted, historical display-name migration and tests included).
TASK-09 and TASK-10 remain out of scope and are not complete.

### 6.1 Historical presentation metadata (owner-approved 2026-12-04)

The owner-approved follow-on added a nullable `presentation_json` column to
`snapshot_ref`, captured during snapshot creation from the locked project
document. Historical device display names now resolve for AI evidence
(presentation names first, frozen generated labels as fallback for legacy
snapshots). The behavioural canonical digest and replay inputs are unchanged.
Full details: [`DECISIONS-04_register.md`](DECISIONS-04_register.md) (D-08-016)
and [`AI-CONTEXT-02_selection-matrix.md`](AI-CONTEXT-02_selection-matrix.md).
