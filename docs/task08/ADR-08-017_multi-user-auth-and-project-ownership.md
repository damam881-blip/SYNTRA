# ADR-08-017 — Multi-user Authentication and Project Ownership

| Field | Value |
|---|---|
| Decision | **C — Multi-user from the start** |
| Decision date | 2026-12-04 |
| Decision owner | Project Owner |
| Status | **ACCEPTED — implementation required** |
| Scope | SYNTRA backend identity, API authorization and project ownership |

## 1. Context

TASK-08 currently validates project and simulation references, including cross-project Ping isolation, but the backend has no authenticated user principal and `Project` has no owner identity. A UUID or a matching `project_id` is not proof that the caller is entitled to access that project. Treating the current API as multi-user without adding identity and ownership would expose project data across accounts.

The Project Owner selected option C: SYNTRA is to support multiple independent users from the beginning. This decision replaces the previously considered local single-user demo boundary.

## 2. Decision

### 2.1 Identity and authentication

Use backend-managed accounts for the initial implementation. This keeps account identity under SYNTRA control and avoids introducing an unselected external identity provider.

- Users register and authenticate with a normalized email address and password.
- Store only a strong password hash (Argon2id); never store or log plaintext passwords.
- Issue short-lived signed bearer access tokens. The signing secret/key must be supplied through deployment configuration, never committed to source control.
- Use opaque, high-entropy refresh tokens stored only as a cryptographic hash in a server-side session record. Rotate refresh tokens on use and revoke sessions on logout.
- A token must identify a stable internal user ID. Never accept a user ID from request JSON, query parameters, or client-controlled headers as the acting principal.
- Inactive, expired, revoked, malformed, or incorrectly signed credentials must fail closed.
- All versioned application API routes require a valid bearer principal. Only the explicitly defined registration, login, refresh, and health routes are public.

Email verification, password recovery, login throttling, deployment secret rotation, HTTPS, and production CORS policy must be specified and enforced before public production exposure. They must not be silently represented as already implemented by this ADR.

### 2.2 Project ownership

- Add a stable user identity to the project ownership model.
- A newly created project is owned by the authenticated principal that creates it.
- Project list queries return only projects owned by that principal.
- Every project read, revision/checkpoint query, topology mutation, Ping operation, AI context lookup, checkpoint, and deletion must verify ownership server-side before data is returned or changed.
- The backend derives ownership from the authenticated principal; it never trusts a caller-supplied owner ID.
- M5 uses one owner per project. Project sharing, teams, organization tenancy, and role-based collaboration are out of scope until separately designed and approved.
- Return the existing not-found semantics for non-owned project IDs where practical, so project existence is not disclosed across accounts. Missing or invalid credentials return 401.

### 2.3 AI-specific authorization

Every AI request, including `GENERAL`, requires an authenticated account. For `PROJECT` and `SIMULATION` scopes, the Context Builder must confirm that the authenticated principal owns the referenced project before loading project documents, Ping results, snapshots, or derived context. Cross-user references fail closed and must not leak whether the referenced resource exists.

The Simulation Engine remains the only authority for network behavior and Ping outcomes. Authentication changes do not grant the AI write access to project or simulation state.

### 2.4 Audit identity

Mutating project actions and project deletion audit records must identify the authenticated actor using a stable internal user identifier. The current default `system` actor must not be used to disguise user-originated actions after authentication is introduced.

## 3. Safe migration of existing data

Existing project rows have no owner today. A migration must not assign them to the first user who registers, infer ownership from UUIDs, or expose them to all users.

The implementation must use an additive migration:
1. Create the user and refresh-session tables.
2. Add a nullable owner reference to existing projects, with an index and foreign key.
3. Set ownership automatically only for projects created after the authenticated API is enabled.
4. Keep legacy rows with no owner inaccessible to ordinary users.
5. Provide a controlled, auditable owner-assignment procedure for legacy project data before any such project is exposed.

The nullable migration state is transitional. New project creation must always set an owner. A later migration may make ownership non-null only after the legacy-data disposition is complete and verified. The migration must be safe both for existing databases and clean installations, including the repository's current initial-migration implementation strategy.

## 4. Required implementation and verification

The implementation is not complete until all of the following are evidenced:

- Registration rejects invalid or duplicate normalized email addresses and stores a password hash.
- Login issues access and refresh credentials without exposing stored hashes.
- Refresh rotates the token; logout revokes the active session; revoked/reused tokens fail closed.
- Missing, malformed, expired, revoked, and inactive-user credentials are rejected.
- Every application route is protected except the explicit public auth/health routes.
- User A cannot list, read, mutate, Ping, request AI context from, checkpoint, or delete User B's project.
- User A cannot use User B's Ping result or snapshot through the AI endpoint.
- Project list results are owner-scoped in the database query, not filtered only in the response layer.
- Audit records identify the authenticated actor.
- PostgreSQL migration tests cover both an existing database with legacy unowned projects and a clean install.
- OpenAPI and API contract tests include the authentication schemes and 401/404 behavior.

## 5. Explicitly out of scope

This decision does not implement project collaboration, shared workspaces, organization/team tenancy, user roles, SSO, social login, a third-party identity provider, or Unity client authentication UI. The Unity client must consume the agreed auth and API contracts when Unity integration begins.

## 6. Consequences

Multi-user isolation becomes a required backend invariant, not a deployment convention. Until the implementation and cross-user test matrix pass, the backend must not be described as multi-user secure and M5 authorization remains open. Unity API-consumer review remains deferred until Unity integration begins; it is not a reason to mark the backend authorization work complete.
