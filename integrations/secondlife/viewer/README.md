# Second Life Viewer Native Integration

This directory is the InRealm2-owned integration/patch workspace for the official Second Life Viewer source tree.

## Source provenance

- Reference repository: https://github.com/danggiatri6-spec/sl-hybrid-viewer
- Reference branch: feature/inrealm-native-render-pipeline
- Reference commit reviewed: e15c9759645ec9817ba54cca7c519d603d58e9bc
- Reference PR: https://github.com/danggiatri6-spec/sl-hybrid-viewer/pull/38
- Product contract: ../../../../docs/architecture/sl-viewer-native-presentation-v1.md

The reference branch contains HybridWorld functionality beyond InRealm's current requirements. Do not copy the entire HybridWorld subsystem.

## Port only these capabilities

1. Native panorama render hook based on the existing Viewer WindLight sky dome and HDRI/equirectangular shader.
2. Viewer-managed local texture loading and GPU binding on the render thread.
3. A presentation-only lifecycle independent of HybridWorld locomotion.
4. Presentation visibility and picking policy for neighboring SL geometry.
5. Teleport, region crossing, disconnect, asset failure and explicit exit cleanup.

## Explicitly exclude from the InRealm port

- HybridWorld locomotion or character controller.
- HybridWorld coordinate transform or independent Avatar position.
- Input interception/routing, WASD/fly overrides or movement packet changes.
- Avatar synchronization, Avatar replication, SL cache export or appearance/attachment transfer.
- Any code that changes simulator-side object, physics, collision, permission or Avatar state.

## Required adaptation

The reference panorama renderer is currently implemented in LLDrawPoolWLSky::renderInRealmPanorama() in lldrawpoolwlsky.cpp and declared in lldrawpoolwlsky.h. It reuses gEnvironmentMapProgram, LLViewerTextureList and the existing sky dome. Adapt it into an InRealm-owned presentation controller; do not leave a dependency on HybridWorldController or HybridWorldSettings in the product patch.

The reference visibility hooks are in pipeline.cpp and hybridworld_viewer_bridge.cpp. Port them only after mapping the actual Viewer object ownership and all render/picking paths. Keep the live SL Avatar and its worn attachments on the normal SL pipeline.

## Current backend descriptor contract

The native Viewer resolves the exact parcel tuple against:

`GET /api/v1/sl/parcels/panorama/resolve?grid_id=...&region_id=...&region_handle=...&parcel_id=...`

For a private Scene, send the InRealm account's `Authorization: Bearer` credential. Public/unlisted published Scenes can resolve without it. Do not send an SL avatar UUID as account authentication.

Only proceed when `assetDelivery.status == "ready"`. Map:
- `sceneId` → `PresentationDescriptor::scene_id`
- `assetDelivery.panoramaAssetUri` → `panorama_asset_uri`
- `manifest.scene` and parcel identity → local presentation metadata
- `manifest.content.environment.rotationDegrees` → `panorama_rotation_degrees`
- `manifest.content.environment.exposure` → `exposure`

The backend grant expires after two minutes and is invalidated when the binding is disabled, deleted, or revised. Fetch referenced files only through the returned HTTPS grant URL. Never persist the grant, log it, or substitute a publisher-supplied origin URL. If the status is `assets_not_uploaded` or `unsupported_scene`, fail closed and retain normal SL rendering.

**Remaining native integration work:** implement the Viewer HTTP request/authentication, parse the descriptor, download/decode the texture asynchronously, upload/bind it on the render thread, and wire region/parcel/disconnect lifecycle callbacks. The current controller remains a lifecycle validator; it does not yet perform network or GPU operations.

## Integration contract

- The normal SL Viewer camera remains authoritative.
- The panorama follows camera orientation and FOV; translation must not create parallax.
- The Viewer fetches a short-lived presentation descriptor from InRealm2. LSL only reports region/parcel binding and presence.
- Asset loading is asynchronous; GPU upload/binding occurs on the render thread.
- Any failed or expired presentation returns to normal SL rendering without changing Avatar behavior.
- No local build or real-SL validation may be claimed until a Windows Viewer build and in-viewer test are recorded.

## Patch layout

Place versioned, reviewable patch files here, with the exact upstream Viewer commit each patch targets. Avoid copying the full upstream Viewer source into this repository. Each patch must include:
- source Viewer commit SHA;
- changed file list;
- rationale and Avatar-boundary review;
- build/test evidence;
- rollback instructions.
