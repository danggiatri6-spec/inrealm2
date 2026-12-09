# Unified InRealm2 Platform Architecture v1

Status: implementation boundary for the unified InRealm2 repository.

## Repository ownership

This repository is the only source of truth for InRealm2 frontend, backend, contracts, tests, deployment and Second Life integration. New product code must not be committed to the reference repositories.

- `inrealm`: inspect/reuse design and implementation patterns selectively; no InRealm2 runtime dependency.
- `sl-hybrid-viewer`: source reference for native Viewer render hooks; port only required presentation code and record source provenance.

## Runtime components

1. **Web application** — creator/owner management and read-only Scene preview. The current Three.js application is a preview renderer, not an SL Viewer substitute.
2. **Backend API** — account/session boundary, Scene catalog and immutable revisions, Scene Pack intake, SL parcel binding, entitlement checks, Viewer descriptor, short-lived scoped delivery grants and audit events.
3. **Scene Pack package** — canonical schema validation, safe archive import/export and deterministic content identity.
4. **LSL gateway** — reports presence and gateway lifecycle only. It cannot inspect the local Viewer camera, change rendering, or authorize access to private content.
5. **Native Viewer integration** — independently authenticates and resolves the current SL region/parcel, fetches a presentation descriptor and renders the panorama in the native render pipeline.

## SL parcel panorama resolution

The binding key is the full tuple:

`grid_id + region_id + region_handle + parcel_id`

The parcel UUID is read from the parcel containing the SL Agent using the supported SL parcel-details API. The Viewer obtains this identity from its own current SL region/parcel state. Gateway-reported values are hints/presence only and are not an authorization input.

Parcel split/join may change parcel UUID and therefore requires rebinding. Ordinary parcel settings/name/build changes do not by themselves imply a new identity.

## Descriptor and asset delivery contract

The authenticated Viewer flow must:

1. Resolve the exact current parcel binding.
2. Recheck world/Scene visibility and the current user's entitlement.
3. Pin the exact immutable Scene Pack revision and panorama asset path/digest.
4. Mint a short-lived, user-bound, narrowly scoped grant through the existing InRealm2 delivery authorization boundary.
5. Return only descriptor metadata and a grant/reference. Never return private storage credentials or publisher-controlled origin URLs.
6. Fetch assets only from the configured trusted delivery origin; verify the manifest and panorama digest before activation.

The first parcel-binding increment may return binding/Scene metadata only. It is not considered complete asset delivery until steps 3–6 and expiry/revocation tests exist.

The current prototype implements a two-minute, short-lived bearer grant scoped to one binding revision and one immutable Scene revision. The resolve response is `ready` only when the referenced panorama asset has been uploaded. Every asset request rechecks grant expiry, publication/visibility, binding active state and binding revision. This is a prototype authorization boundary, not device-bound cryptographic authentication; production should bind grants to an authenticated Viewer session and use a dedicated object store/CDN with digest verification.

## Avatar authority (non-negotiable)

Avatar transform, locomotion, collision/physics, animation, appearance, wearables, attachments, HUD, inventory, interactions, region/parcel state and simulator updates remain entirely SL-authoritative.

No InRealm Avatar entity, transform, locomotion controller, physics simulation, avatar replication protocol, copied SL cache, appearance payload or attachment payload may be created or transmitted.

Presentation state is a separate local Viewer subsystem. It must not intercept or alter SL movement/input packets or simulator updates. On any failure or lifecycle transition, it restores ordinary SL rendering without changing Avatar state.

## Spatial Stream Audio

The proposed tenant-configurable spatial audio contract is documented in [Spatial Stream Audio v1](spatial-stream-audio-v1.md). It defines one anchor per stream and a centered cube whose edge length is configured in meters. The listener is the real SL Avatar position in region-local XYZ coordinates; this feature must not introduce an InRealm Avatar or alter SL movement, physics or simulator authority. This is a documented feature proposal, not an implementation-complete capability.

## Parallel workstream boundaries

- Backend: `backend/`, backend migrations, API contracts and backend tests.
- Web: `web/` and web-specific tests; consumes documented API contracts.
- Viewer: `integrations/secondlife/viewer/` and C++ tests; consumes the authenticated descriptor contract.
- LSL: `integrations/secondlife/lsl/`; presence only.
- Shared schemas/contracts: changes require coordination and versioned updates.

Avoid concurrent edits to the same files. Integrate through small PRs against main; do not merge draft work solely to make branches appear unified.

## Acceptance gates

- Backend: owner isolation, parcel identity matching, binding revision invalidation, entitlement checks, grant expiry/revocation, asset digest verification.
- Web: authenticated management UI, preview ticket handling, safe loading/error states and no private asset URL leakage.
- Viewer: native panorama render pass, local geometry/picking policy, fail-closed lifecycle, Windows build and real SL smoke test.
- Avatar regression: before/after presentation, teleport, region crossing, parcel change, disconnect and failure leave every SL Avatar/simulator state unchanged.
