# Native Viewer panorama patch set

## Exact source target

- Upstream Second Life Viewer repository: `secondlife/viewer`
- Base commit: `dafb28b207a4c0f96235a3789f289d5c843025a2`
- Narrow rendering reference inspected: `danggiatri6-spec/sl-hybrid-viewer`
- Reference branch commit: `e15c9759645ec9817ba54cca7c519d603d58e9bc`

## Patch 0001

`0001-inrealm-native-panorama-renderer.patch` adds the InRealm panorama to the native WindLight sky draw pool. It uses the Viewer HDRI/equirectangular shader and existing sky dome. It is designed to replace the entire sky presentation pass, so WindLight sun/moon/stars/clouds are not drawn over the panorama.

Before applying:
1. Place `inrealm_presentation_controller.h/.cpp` and `inrealm_viewer_bridge.h/.cpp` in `indra/newview/`.
2. Add `inrealm_presentation_controller.cpp` and `inrealm_viewer_bridge.cpp` to the Viewer `newview` source list.
3. Apply the patch from the upstream Viewer root with `git apply --check`, then `git apply`.
4. Build the Windows Viewer and run the lifecycle test.

## Render-thread and asset rules

The draw pool reads only `panorama_local_cache_path`, a local file that must already have been fetched through the authenticated InRealm2 delivery API and SHA-256 verified by the asset-loading layer. Network requests, grant redemption, disk writes and digest calculation must not happen in the render pass. GPU texture binding occurs on the render thread.

The patch intentionally has no dependency on HybridWorldController, HybridWorldSettings, character controllers, SL input routing, Agent movement or Avatar replication. It does not yet implement the asynchronous Viewer-side HTTP/grant/download/cache adapter; that is a separate integration task before activation can be wired end-to-end.

## Known validation boundary

The patch file has been authored against the stated upstream source revision, but it has not yet been applied to a full local Viewer checkout or compiled as a Windows Viewer. The standalone C++14 lifecycle test does not validate Viewer renderer symbols, shader behavior, object filtering or GPU resource lifetime.

## Rollback

Remove the two added includes, the panorama texture statics, the `renderInRealmPanorama` declaration/definition, and its early-return call in `LLDrawPoolWLSky::renderDeferred`. Remove the two InRealm bridge/controller source files from the Viewer source list. Normal WindLight rendering is then restored.
