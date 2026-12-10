# Scene Pack and Second Life Gateway Migration Gap Audit

**Audit date:** 2026-12-10  
**Target branch:** `integration/import-inrealm-platform-backend`  
**Scope:** Direct source comparison of the Python FastAPI Scene/SL routes, the Scene Pack v1 contract, Go platform HTTP registration, and Go private scene-origin manifest parser.

## Executive finding

The Go platform is a strong candidate for the authoritative identity, world, membership, authorization, land, terrain, and shared-runtime backend. It is **not yet a drop-in replacement** for the existing Python FastAPI service.

Two compatibility gaps block a safe FastAPI shutdown:

1. The existing Second Life LSL region gateway still calls Python-only gateway, binding, and region-presence endpoints.
2. Python Scene Pack v1 and Go Scene Delivery manifest v1 are different wire formats and different asset models. A Scene Pack cannot be passed unchanged to the Go scene-origin.

Do not remove or disable the Python service until both gaps have an implemented, tested replacement and an explicit data migration/rollback plan.

## 1. Existing Python SL gateway contract

Source files:

- `backend/app/routers/gateways.py`
- `backend/app/routers/sl.py`
- `backend/app/security.py`
- `integrations/secondlife/lsl/inrealm2_region_gateway.lsl`

The LSL script sends an HTTP POST to `/api/v1/sl/region-presence`, supplies `X-InRealm-Gateway`, and sends an avatar UUID. Python validates the gateway token by hashing it and resolving a non-revoked gateway credential. The route then:

1. Finds an enabled RegionBinding for that gateway.
2. Resolves the bound Scene and requires it to be published with a current revision.
3. Creates a short-lived PreviewTicket bound to Scene, revision, avatar and gateway.
4. Returns a URL under `/preview/{ticket}`; the LSL script opens that URL for the avatar.

Owner APIs currently manage gateway creation/list/revocation and RegionBinding creation/list. The raw gateway token is revealed only at creation; the stored credential is a hash.

### Go parity status

The inspected Go API registration in `platform-go/cmd/inrealm/main.go` registers identity, worlds, members, Scene Package catalog, download grants, runtime, entities, land, terrain and optional upload quarantine. No equivalent `/api/v1/gateways`, `/api/v1/bindings`, or `/api/v1/sl/region-presence` route is registered.

The Go platform therefore does not currently accept the existing LSL gateway protocol. Its device authorization flow is for native Viewer account sign-in; it is not a replacement for the region handoff flow.

### Required migration

Implement a Go SL compatibility adapter with:

- Gateway credential creation/list/revocation and hashed, one-time-revealed credentials.
- Region-to-Scene/World binding management with owner authorization.
- Region-presence endpoint that authenticates the gateway, resolves the configured binding, and issues a narrowly scoped, short-lived handoff capability.
- A compatibility response understood by the current LSL script, or a versioned LSL update deployed in coordination with the API.
- Rate limiting, replay/expiry handling, audit logging and revocation tests.

Do not use an SL avatar UUID as the InRealm account identity or authorization principal. It may be retained only as a bounded handoff/presentation reference where necessary.

## 2. Scene authoring and asset model parity

Python `backend/app/routers/scenes.py` currently provides:

- Scene create/list/get/update.
- Scene duplication, including latest revision and asset links.
- Per-Scene asset upload.
- Revision creation after Scene Pack manifest validation and referenced-asset existence checks.
- Revision retrieval.

Python stores the Scene Pack manifest JSON and associates its referenced assets with immutable revision records. The reusable validator/packer is `packages/scene_pack/inrealm_scene_pack.py`, with schema `schemas/scene-pack-v1.schema.json`.

The Go platform currently provides a different layer:

- World-scoped Scene Package catalog and immutable package version metadata.
- Publishing package metadata and manifest digest.
- Entitlement/access checks, signed short-lived download grants, and private origin delivery.
- Owner-authenticated upload-intake into quarantine when configured.

Upload quarantine is intake only. It does not extract, validate, convert, promote, or publish a Scene Pack. Go's catalog does not implement the Python Scene authoring/revision CRUD workflow.

## 3. Manifest incompatibility

Python Scene Pack v1 root fields are:

- `format = "inrealm-scene-pack"`
- `formatVersion = 1`
- `scene`
- `content`

The content model can include an environment panorama, multiple GLTF model references, transforms, and thumbnail references.

Go scene-origin's current `manifestV1` expects a different flat structure:

- `schema_version`
- `scene_id`, `scene_version`
- `scene_file`, `scene_sha256`
- `coordinate_system`
- optional `collision_file` / `collision_sha256`
- optional `heightmap_file` / `heightmap_sha256`
- spawn and ground values, `license`, and `source`

The Go parser uses `json.Decoder.DisallowUnknownFields()`, requires the package identity/version to match signed grant claims, and currently allows one GLB plus optional CSV collision/heightmap assets. The Python Scene Pack root shape is therefore not accepted by the Go origin parser. This is a real protocol mismatch, not merely a URL or endpoint configuration difference.

### Required migration

Keep Scene Pack v1 as the creator-facing authoring/import/export format unless a separately reviewed versioned format change is approved. Add an explicit publisher/conversion stage that:

1. Validates the complete Scene Pack and all referenced asset bytes.
2. Resolves and packages the environment and model assets into a deterministic delivery artifact compatible with the Go origin, or proposes a versioned Go origin manifest that natively supports the full Scene Pack asset graph.
3. Emits the Go delivery manifest with immutable package identity/version, coordinate system, all required SHA-256 digests, source/license and supported terrain/collision metadata.
4. Publishes immutable bytes to quarantine/private origin and verifies digests before catalog registration.
5. Registers the package in the Go world catalog only after successful validation and promotion.
6. Has round-trip and negative tests for missing assets, path traversal, unsupported formats, digest mismatch, unknown fields, package/version mismatch and duplicate publication.

A direct JSON rename or a Viewer-side URL rewrite is insufficient. In particular, the Go origin's single-GLB model does not automatically preserve a Scene Pack's panorama and multiple independent model references.

## 4. Recommended service boundary

| Capability | Recommended owner | Migration status |
|---|---|---|
| Identity, OIDC, device login, sessions | Go platform | Implemented foundation |
| World catalog, membership, permissions | Go platform | Implemented foundation; policy coverage still has documented gaps |
| Land, terrain, runtime state | Go platform | Implemented foundation; not full authoritative physics |
| Scene Pack schema, creator CLI, import/export | Python package (stateless library/tooling) | Retain |
| Scene authoring/revision UI API | Transitional Python service or a future dedicated authoring API | Not migrated |
| Scene Pack validation and publishing conversion | Python package/tooling initially, invoked through a reviewed publisher boundary | Not integrated end-to-end |
| Immutable package grants and private byte origin | Go platform + scene-origin | Implemented foundation; production CDN/hardening remains |
| SL gateway credentials, bindings, region handoff | Python today; migrate to Go SL adapter | Go replacement absent |
| Three.js preview bootstrap and per-asset preview grants | Python today | Go replacement absent |

## 5. Safe cutover gates

FastAPI may be reduced or retired only after all of the following are true:

- Go SL gateway endpoints exist and the current LSL script has a tested compatible handoff.
- Gateway rotation/revocation and per-Region binding behavior have integration tests.
- A tested Scene Pack-to-delivery publishing path preserves all supported Scene Pack content.
- Existing Python Scene IDs, revisions, asset hashes, gateway credentials and bindings have an explicit PostgreSQL mapping/backfill strategy.
- Go owner identity is mapped to Scene ownership without trusting client-supplied owner IDs.
- Preview ticket and asset-grant semantics have an equivalent secure replacement.
- End-to-end tests cover LSL region presence -> handoff -> authenticated/authorized package grant -> origin manifest/assets -> Viewer verification.
- Rollback can restore the previous Python route and data path without losing new Scene revisions or gateway state.

## Source locations inspected

- `backend/app/main.py`
- `backend/app/routers/scenes.py`
- `backend/app/routers/gateways.py`
- `backend/app/routers/sl.py`
- `backend/app/routers/preview.py`
- `backend/app/security.py`
- `packages/scene_pack/inrealm_scene_pack.py`
- `schemas/scene-pack-v1.schema.json`
- `integrations/secondlife/lsl/inrealm2_region_gateway.lsl`
- `platform-go/cmd/inrealm/main.go`
- `platform-go/internal/world/scenes.go`
- `platform-go/internal/world/scenes_http.go`
- `platform-go/internal/world/scene_entitlements.go`
- `platform-go/internal/world/scene_plan_mappings.go`
- `platform-go/internal/world/scene_download_grants.go`
- `platform-go/internal/scenedelivery/handler.go`
- `platform-go/docs/VIEWER_INTEGRATION_V1.md`

This is a source-level compatibility audit. It does not claim a successful live deployment or end-to-end runtime test.
