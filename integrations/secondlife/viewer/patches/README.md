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


## Patch 0002 — local SL world visibility

`0002-inrealm-world-visibility-render.patch` wires the narrow bridge into three native Viewer collection paths:

- `LLPipeline::updateCull`: skips positively world-only terrain, water, void-water, grass and tree partitions, and the separate VO-cache partition while presentation is active.
- `LLPipeline::postSort`: filters opaque draw infos through `InRealmViewerBridge::shouldRenderDrawInfo`.
- `LLPipeline::postSort`: filters ordinary alpha groups through `shouldRenderSpatialGroup`.

The bridge implementation is in `inrealm_viewer_bridge.cpp`. It preserves Avatar bodies, HUD attachments, explicit attachments and Avatar-ancestor objects. It does not classify an object as an attachment merely because it is rigged. Unknown/null objects and unclassifiable groups pass through.

**Intentional conservative limits:** do not suppress the entire VOLUME or BRIDGE partition because Avatar attachments may share those paths. Rigged-alpha groups remain untouched until their Avatar-vs-world ownership can be established safely. This means some world Animesh/rigged alpha content may remain visible in this increment.

**Picking is not included in Patch 0002.** The ordinary spatial candidate hook and the separate GLTF picking path remain separate work. Do not post-reject a nearest hit after its ray endpoint has already been shortened; that can prevent a farther valid Avatar/attachment hit from being discovered.

Before Viewer build:
1. Copy the updated `inrealm_viewer_bridge.h/.cpp` into `indra/newview/`.
2. Ensure both bridge and presentation controller source files are in the `newview` target.
3. Apply Patch 0001 and Patch 0002 from the pinned upstream root using `git apply --check` first.
4. Build the Windows Viewer and run the Avatar/attachment/neighbor-object regression checklist.

Patch 0002 is authored against the same pinned upstream revision as Patch 0001. It has not yet been applied to a full local Viewer checkout or compiled; treat it as an integration candidate, not a validated binary.


## Patch 0003 — Viewer source registration

`0003-inrealm-viewer-source-registration.patch` adds `inrealm_presentation_controller.cpp` and `inrealm_viewer_bridge.cpp` to the pinned upstream `indra/newview/CMakeLists.txt` source list. Apply it after staging the four bridge/controller files and before configuring/building the Viewer.
