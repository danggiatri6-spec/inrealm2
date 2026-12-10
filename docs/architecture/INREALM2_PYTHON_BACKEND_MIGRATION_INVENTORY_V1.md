# InRealm2 Python Backend Migration Inventory v1

Date: 2026-12-10
Status: audit inventory; no Python backend feature is approved for deletion.

## Architecture decision

The original `danggiatri6-spec/inrealm` Go modular monolith with PostgreSQL is
the canonical backend. The Python/FastAPI + SQLAlchemy + SQLite service in
this repository is a local prototype and compatibility inventory, not a
second authority. InRealm2 must consume the canonical Go APIs and runtime
contracts. Migration must preserve useful workflows before the Python service
is retired.

## Current Python service inventory

Entry point: `backend/app/main.py`

- FastAPI app, permissive development CORS, startup schema creation, health
  endpoint, local static UI/viewer mounts.
- Routers mounted: `scenes`, `gateways`, `sl`, `preview`.

Persistence: `backend/app/database.py`, `backend/app/models.py`

- SQLite file selected by `INREALM_DATA_DIR`; SQLAlchemy
  `Base.metadata.create_all` at startup, not a versioned production migration
  system.
- Tables/models: `Scene`, `SceneRevision`, `Asset`, `RevisionAsset`,
  `GatewayCredential`, `RegionBinding`, `PreviewTicket`, `AssetGrant`.
- Scene assets are content-addressed by SHA-256 and stored on the local
  filesystem under a two-level hash path (`backend/app/storage.py`).

Owner and gateway security:

- `backend/app/security.py` exposes owner-key authentication, opaque IDs,
  token hashing/verification, and gateway-token resolution.
- `gateways.py` supports gateway create/list/revoke and region binding
  create/list.
- `sl.py` exposes `POST /region-presence` with an in-memory rate limiter.
- `preview.py` redeems short-lived preview tickets, returns viewer bootstrap
  data, and serves assets through short-lived asset grants.

Scene authoring:

- `scenes.py` supports scene create/list/get/update/duplicate, asset upload,
  and immutable revision/asset-link snapshots.
- Scene package validation and delivery are separate from the core owner
  records and must remain content-addressed/versioned when migrated.

## Canonical Go migration mapping

| Python capability | Canonical Go target | Migration treatment |
|---|---|---|
| Owner identity/key | `internal/identity` + `internal/authorization` | Replace shared dev owner key with authenticated user/session and explicit policy. |
| Scene records | `internal/world` World/Scene APIs | Map prototype Scene IDs and lifecycle into canonical World/Scene identities; do not create a second Scene authority. |
| Scene revisions and package validation | `internal/world` scene package APIs + `internal/scenedelivery` | Preserve immutable revision and manifest semantics; use Go package validation and delivery contracts. |
| Content-addressed assets | `internal/scenedelivery` and canonical storage configuration | Preserve SHA-256 identity, media type, size limits, authorization, and immutable revision links. |
| Gateway credentials | Runtime/session identity in `internal/identity` and `internal/world` | No blind table copy. Define a scoped connector principal and rotation/revocation contract. |
| Region bindings | World/Scene entitlement and runtime binding policy | Resolve ownership, Scene grant, region binding, and revocation semantics before migrating records. |
| SL region presence | `internal/world` runtime presence/event APIs | Treat the Python endpoint as a legacy adapter; do not create a parallel Presence authority. |
| Preview tickets | `internal/world/scene_download_grants.go` | Map ticket audience, expiry, redemption, Scene revision, and Avatar binding to canonical grants. |
| Asset grants | `internal/world/scene_download_grants.go` + `internal/scenedelivery` | Use scoped, expiring, revision-bound grants and canonical asset delivery. |
| Health/static web hosting | Go health endpoint and deployment/static hosting | Keep operational concerns outside domain persistence. |

## Data and behavior that must be preserved

1. Immutable Scene revision snapshots and the exact asset digest selected for
   each asset path.
2. Scene duplication semantics, including source Scene provenance and copied
   latest revision content.
3. SHA-256 content identity, upload size limits, media types, and asset path
   hygiene.
4. Gateway credential hashing, revocation, rotation, owner scoping, and
   per-region binding authorization.
5. Preview ticket expiry, one-time redemption semantics where configured,
   viewer bootstrap contents, and Avatar/Scene/revision binding.
6. Asset grant expiry and exact revision/path/digest authorization.
7. SL gateway presence input validation, rate limiting, and the mapping from
   external SL region identity to a canonical World/Scene/Runtime context.

## Security and production gaps to resolve

- The default owner API key is a development fallback and must not become a
  production credential model.
- CORS currently allows every origin with credentials; production origins
  must be explicit and reviewed.
- SQLite `create_all` is not a production migration strategy.
- In-memory rate limiting is process-local and resets on restart.
- Local filesystem storage needs a canonical object-store adapter and
  retention/garbage-collection policy before multi-instance deployment.
- Every gateway, preview ticket, and asset grant must be re-authorized against
  current owner/Scene entitlement state, not trusted solely because a token
  was previously issued.
- The Python and Go services must never both write authoritative versions of
  the same Scene, asset, membership, grant, or runtime state.

## Migration sequence

1. Keep the Python service read-only/compatibility-only for existing prototype
   workflows while the Go APIs are audited.
2. Build a field-by-field schema mapping and export/import tool; include
   row-count, digest, revision-link, and authorization reconciliation.
3. Implement missing Go connector/region-binding semantics only after their
   authorization contract is agreed.
4. Point the InRealm2 owner UI, viewer bootstrap, and gateway adapter at the Go
   API; use a compatibility adapter only at the boundary.
5. Run dual-read comparisons and workflow acceptance tests. Do not dual-write
   two databases.
6. Freeze Python writes, verify all migrated records and asset digests, then
   retire SQLite as an authority. Preserve the Python prototype source until
   the cutover is accepted.

## Explicit non-goals

- Do not copy the Python SQLite schema into PostgreSQL as a second parallel
  domain model.
- Do not replace Go/PostgreSQL with Python/FastAPI.
- Do not delete scene packages, gateway/SL workflows, preview delivery, or
  asset grants simply because they are not yet mapped one-to-one.
- Do not let the InRealm Mode Viewer become dependent on Python backend APIs.
