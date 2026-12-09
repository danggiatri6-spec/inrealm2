# InRealm Backend Reuse and SL Viewer Presentation Adapter — v1

**Status:** integration contract; implementation not yet complete.  
**Product repository:** `danggiatri6-spec/inrealm2`  
**Backend source of truth/reference:** `danggiatri6-spec/inrealm`

## 1. Decision

InRealm2 must reuse and adapt the existing InRealm backend. Do not create a parallel identity, world, Scene Pack, asset, claim, entitlement, or deployment system in InRealm2.

The existing `inrealm` repository remains the backend implementation source. InRealm2 owns only the SL Viewer integration contract, the SL-specific binding/presence adapter, and any narrowly scoped API changes required for native Viewer presentation.

Reference implementation branches in `inrealm` (review current branch heads before porting):
- `feat/username-password-auth-v1`: username/password identity and opaque session issuance.
- `feat/creator-scene-save-as-v1`: Creator source projects, immutable revisions, Save As, scene claims and deployment records.
- `feat/creator-asset-upload-v1`: quarantined asset intake and immutable asset versions.
- `feat/creator-deterministic-manifest-v1`: deterministic scene manifest/build pipeline.
- `feat/skybox-world-bindings-v1`: SL grid/region/skybox-to-world Scene Package binding and resolution.
- `main`: existing world catalog, published Scene Packages, entitlement checks, short-lived download grants and private asset origin.

Important source files to inspect before porting include:
- `internal/identity/password_http.go`
- `internal/world/creator_scenes.go`
- `internal/world/creator_assets.go`
- `internal/world/scene_claim_keys.go`
- `internal/world/scene_deployments.go`
- `internal/world/scene_download_grants.go`
- `internal/world/skyboxes.go`
- `docs/runtime/SL_SKYBOX_BINDINGS_V1.md`
- `docs/CREATOR_SOURCE_PROJECTS_AND_SL_DELIVERY_V1.md`
- `docs/CREATOR_ASSET_STORE_AND_SCENE_BUILD_V1.md`

These are source references, not a claim that every feature branch has already been merged into `inrealm/main`. Port or merge deliberately after branch-head, migration-number, API and test review. Never cherry-pick conflicting migration files blindly.

## 2. Reuse map

| InRealm capability | InRealm2 integration use | Rule |
|---|---|---|
| User identity + opaque access/refresh sessions | Viewer independently authenticates to backend | Never ask for SL password or treat SL UUID as InRealm authentication |
| World catalog and owner/admin membership | Resolve the InRealm account's authorized world | Do not duplicate world ownership tables |
| Creator source projects + immutable revisions + Save As | Author and version the source Scene | Save As creates a separate source project; do not mutate published package bytes |
| Creator asset intake + immutable asset versions | Store authorized panorama and optional static-scene assets | Quarantine, validate, digest and pin versions; no SL cache ingestion |
| Deterministic manifest/build + Scene Package publishing | Produce immutable Viewer-delivery package | A package is not a mutable source project |
| Scene claim keys and deployments | Claim purchased/free Scenes and deploy to an InRealm world | Keep claim, entitlement, deployment and hosting lifecycle distinct |
| Short-lived scoped download grants + private origin | Deliver only authorized panorama/Scene Pack bytes | Recheck entitlement; no public origin URL or long-lived asset URL |
| SL Skybox binding | Reuse identity model for SL-to-InRealm binding | Extend with parcel-scoped binding; do not require a rezzer volume when parcel identity is the binding key |

## 3. New SL presentation adapter (narrow scope)

The current `inrealm` Skybox binding resolves a 3D region-local volume using grid, region UUID/handle, skybox object UUID and coordinates. The InRealm2 product requirement is parcel-triggered, panorama-only presentation. Therefore add a parcel binding adapter rather than forcing the old volume model onto every parcel.

Minimum binding identity:
- grid key;
- region UUID and region handle;
- parcel UUID (or a documented stable parcel identity available from the supported SL grid);
- target InRealm world ID;
- published Scene Package ID and room key;
- enabled/revision metadata.

The SL Gateway may report only presence/binding identity and visitor lifecycle. It must not supply trusted InRealm user identity, decide entitlement, or control local rendering. Treat all Gateway fields as untrusted until validated against a registered binding.

The Viewer independently authenticates to InRealm and requests a presentation descriptor. The backend verifies:
1. Viewer InRealm session is valid;
2. binding is active and matches the observed grid/region/parcel;
3. world is active and visible to this account;
4. package belongs to that world and is published;
5. current scene entitlement/claim/deployment policy permits access.

The response is a minimal presentation descriptor containing binding revision, scene/package identity, panorama asset reference, orientation/exposure metadata, and short-lived scoped asset grant/reference. It must not include source storage paths or private origin credentials.

The Viewer loads the panorama locally through its native render pipeline. Asset bytes are fetched through the existing scoped delivery boundary. Do not create an InRealm runtime Avatar, movement controller, Avatar session, or WebSocket Avatar replication for this presentation-only feature.

## 4. Explicitly do not reuse the existing Avatar runtime for this feature

The existing `inrealm` runtime has room sessions, WebSocket tickets, presence and Avatar presentation-state synchronization. Those capabilities are not part of this SL parcel panorama integration.

For this product:
- Avatar position, rotation, movement, flight, collision, animation, appearance, wearables, attachments, HUD, inventory and interaction remain exclusively authoritative in Second Life.
- Do not call Runtime enter-world/session endpoints to represent an SL Avatar.
- Do not create an InRealm Avatar record or Avatar transform.
- Do not transfer SL cache, appearance or attachment assets.
- Do not send SL movement packets to InRealm or alter simulator updates.
- A local Viewer visibility filter may affect rendering and picking only; it must not modify SL simulator physics or object state.

## 5. API shape to add after backend source audit

Proposed SL adapter surface (final routes and schemas must be reconciled with the existing OpenAPI document in `inrealm`):

- Owner/admin management: create, update, disable and inspect a parcel presentation binding.
- Gateway presence: authenticated, replay-safe report of region/parcel presence; presence is advisory and cannot grant access.
- Viewer resolve: authenticated lookup using the current grid/region/parcel identity.
- Viewer descriptor: return the authorized presentation descriptor and scoped asset grant.

Use a dedicated Gateway credential with rotation/revocation and narrow binding scope. Do not reuse a Viewer access token as an LSL secret. Do not place long-lived credentials in publicly readable object descriptions or scripts. Do not assume LSL can read Viewer camera state or invoke the native render pass.

## 6. Migration and implementation sequence

1. Audit the current `inrealm/main` and the listed feature branch heads; record exact SHAs and migration versions.
2. Selectively integrate identity, Creator source projects/Save As, asset intake, deterministic build, claims/deployments and scoped delivery into the canonical InRealm backend. Resolve migration-number collisions before merging.
3. Extend the existing SL binding model with parcel identity and an explicit presentation-only mode; preserve the existing Skybox volume API for its current clients.
4. Add Viewer-authenticated descriptor resolution and narrowly scoped Gateway presence reporting.
5. Add contract/integration tests for cross-account access, disabled binding, region/parcel mismatch, package revocation, expired/replayed Gateway credentials and short-lived asset grants.
6. Connect the descriptor to the native Viewer panorama renderer only after the backend contract and render lifecycle are stable.

## 7. Acceptance criteria

- InRealm2 has no duplicate users/worlds/scene package/asset/claim/entitlement database.
- An SL parcel binding resolves only for an authenticated, currently entitled InRealm Viewer session.
- A Gateway presence event alone can never reveal a private Scene or issue an asset grant.
- The Viewer receives only the panorama presentation descriptor and scoped asset access needed for local rendering.
- Exit, parcel change, region crossing, disconnect, expired descriptor or failed asset load clears local presentation.
- No InRealm Avatar state is created or changed; SL Avatar behavior remains unchanged.
- Tests prove authorization and lifecycle behavior. Do not claim Windows Viewer build or live-SL validation until actually run.

## 8. Source links

- Backend repository: https://github.com/danggiatri6-spec/inrealm
- Creator Save As branch: https://github.com/danggiatri6-spec/inrealm/tree/feat/creator-scene-save-as-v1
- Asset upload branch: https://github.com/danggiatri6-spec/inrealm/tree/feat/creator-asset-upload-v1
- Username/password auth branch: https://github.com/danggiatri6-spec/inrealm/tree/feat/username-password-auth-v1
- Skybox binding branch: https://github.com/danggiatri6-spec/inrealm/tree/feat/skybox-world-bindings-v1
