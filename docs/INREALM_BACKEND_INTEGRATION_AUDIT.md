# InRealm backend audit and InRealm2 integration plan

**Audit date:** 2026-12-10  
**Source:** `danggiatri6-spec/inrealm`, `main` at `f5b6f136b1e1d16235bdf7dff0d323c870b09089`  
**Target:** `danggiatri6-spec/inrealm2`.

## Executive decision

Import the Go backend as an isolated module under `platform-go/`. Do not
overwrite or immediately replace the existing FastAPI application. The two
projects have different responsibilities and data models.

The Go backend is the platform control-plane/runtime foundation: identity,
world catalog, membership, authorization, sessions, shared runtime, terrain,
land and durable events. The existing InRealm2 Python service remains the
Scene authoring and delivery-adapter surface for now: Scene CRUD/revisions,
Scene Pack validation/import/export, content-addressed local assets, preview,
Web Viewer bootstrap and SL region gateway.

This is a source integration, not a completed service integration. There is
no automatic SQLite-to-PostgreSQL migration, no unified login yet, and no
reverse-proxy/API routing change in this patch.

## Architecture and compatibility findings

| Area | Go platform backend | Existing InRealm2 | Decision |
|---|---|---|---|
| Language/runtime | Go 1.23, net/http | Python, FastAPI | Keep separate modules/processes |
| Database | PostgreSQL, embedded SQL migrations | SQLite, SQLAlchemy create_all | PostgreSQL becomes platform system of record; retain local Scene DB until migration plan |
| Identity | OIDC, opaque sessions, refresh rotation, device flow | One shared local owner API key | Go is canonical identity; replace local auth before public deployment |
| World model | world / instance / session / entity | Scene / revision / asset / binding | Map explicitly; do not equate Scene with World |
| Assets | immutable scene package catalog + signed grants/origin | content-addressed local assets | Add publishing/ingestion adapter; do not expose local file paths |
| Realtime | WebSocket tickets, presence, durable events, ACK/replay, snapshots | preview tickets only | Preserve preview tickets; use Go tickets for world runtime |
| Terrain/land | chunk persistence, parcel/land foundation | static glTF composition | Adopt with a versioned Scene/terrain contract |
| SL integration | compatibility adapter boundary | LSL region gateway | Keep LSL as entry handoff; never use SL UUID/parcel as InRealm authorization |

### Existing Go capabilities verified from source tree and documentation

- OIDC discovery and signed ID-token verification; multiple configured issuer
  registry; OAuth authorization-code login with state, nonce and PKCE.
- Opaque first-party access/refresh sessions, atomic refresh rotation,
  token-family replay detection and session revocation/management.
- World catalog, owner/member roles, visibility and resource-scoped grants.
- Scene package catalog, package entitlements, plan mappings, signed
  short-lived download capabilities and a separate local filesystem origin.
- Shared world instance entry, single-use WebSocket tickets, presence leases,
  entity/audio/terrain event persistence, per-process durable dispatch,
  ACK/replay and recovery snapshots.
- Terrain chunk API and replication contract; land regions/parcels/cells and
  land-impact compatibility foundations.

## Important limitations

1. Authoritative movement, collision simulation, AOI-scale replication and
   full world simulation are incomplete. Avatar-state replication is
   presentation synchronization, not authoritative movement.
2. Terrain/water documentation is a domain contract. It defines shared
   terrain/seabed elevation and derived water depth; it does not implement
   Viewer water rendering, wave shaders, reflections or swimming presentation.
3. The private scene origin is a local filesystem adapter, not production
   CDN/object-storage delivery. Production publishing, immutable deployment,
   hardened filesystem handling and operational hardening remain.
4. The Go scene catalog references a world-scoped package/version and
   manifest digest/origin. InRealm2 stores Scene revisions and assets in a
   local content-addressed store. These models are not directly interchangeable.
5. No payment processor integration is present or implied. Subscription and
   entitlement infrastructure is dormant until a trusted purchase signal exists.

## Security and operational audit

### Go source

- Positive: OIDC issuer/audience/signature/expiry validation, PKCE/state/nonce,
  encrypted PKCE verifier storage, opaque token hashes, refresh replay family
  revocation, one-time WebSocket tickets, explicit tenant/instance scoping,
  bounded terrain JSON and optimistic terrain versions.
- Positive: migrations are embedded and transactionally applied under a
  PostgreSQL advisory lock. The migration ledger uses full filenames, so the
  two `008_*.sql` migrations are distinct and are not a version-key collision.
- Guardrail: `INREALM_DEV_AUTH` trusts a caller-supplied user ID and must stay
  disabled outside isolated local development.
- Guardrail: keep signing/encryption private keys only in server secret
  storage; scene-origin receives only the public verification key and a
  read-only package volume.
- The Go tests have not yet been executed in the target repository. The new
  CI workflow must pass before merge.

### Existing InRealm2 issues to fix before public deployment

- `INREALM_OWNER_API_KEY` defaults to a known development string.
- All owner API requests resolve to the same literal `local-owner` identity.
- CORS is configured with wildcard origins and credentials enabled.
- SQLite `create_all` is not a versioned production migration strategy.
- Asset upload reads the full uploaded body into memory before persistence;
  verify enforced limits and add streaming/backpressure for concurrent uploads.
- LSL gateway defaults to loopback HTTP and must be configured with a trusted
  HTTPS public endpoint and unique revocable gateway credential.

These issues are not silently changed by this source import; they remain
integration blockers.

## Required integration sequence

### Phase 1 — isolated source import

- Put the complete Go module and its migrations/docs under `platform-go/`.
- Preserve original source files and module path.
- Add target-repository CI for Go formatting, module tidiness, race tests,
  PostgreSQL integration tests, vet and build.
- Do not change existing FastAPI routes or Scene Pack contract.

### Phase 2 — runtime verification

- Run Go CI in this repository and resolve failures.
- Run Python Scene Pack tests unchanged.
- Add a PostgreSQL-backed local compose profile without deleting SQLite
  developer workflow.
- Validate Windows PowerShell startup as well as Linux CI.

### Phase 3 — explicit platform/Scene adapter

- Define stable identity mapping: InRealm user ID owns Scenes; never trust
  client-supplied owner IDs or SL avatar UUID as account identity.
- Map Scene + immutable revision to world-scoped package + immutable package
  version + manifest SHA-256.
- Publish validated Scene Pack bytes into a private immutable origin before
  registering package metadata in Go.
- Use Go OIDC/first-party sessions for owner operations; establish a narrow,
  authenticated service-to-service contract for Python-to-Go calls.
- Preserve gateway credential hashing, preview ticket visitor/region scope,
  and short-lived asset grants. Do not forward user tokens to scene-origin.
- Add migration/backfill and rollback plan before moving SQLite Scene records.

### Phase 4 — converge APIs and storage

- Route platform identity/world/membership/entitlement through Go.
- Keep Scene editor/pack validation as a dedicated module/service until
  equivalent Go functionality exists or a reviewed service boundary is chosen.
- Move durable platform state to PostgreSQL; migrate Scene data separately.
- Replace local preview/asset delivery with signed immutable package delivery
  only after end-to-end digest and authorization tests pass.

## Merge gates

- Go workflow green, including PostgreSQL integration tests and race tests.
- Existing Scene Pack tests green.
- No production traffic cutover in this import PR.
- No development-header authentication or default development key enabled in
  deployment configuration.
- API and data migration plan reviewed before any destructive change.
