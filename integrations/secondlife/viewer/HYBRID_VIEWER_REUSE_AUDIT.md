# Hybrid Viewer Reuse Audit — InRealm Panorama

**Audit date:** 2026-12-09  
**Reference repository:** `danggiatri6-spec/sl-hybrid-viewer`  
**Reference branch:** `feature/inrealm-native-render-pipeline`  
**Reference commit:** `e15c9759645ec9817ba54cca7c519d603d58e9bc`  
**Destination repository:** `danggiatri6-spec/inrealm2`

## Decision

Do not rebuild the InRealm panorama renderer from scratch. The existing Hybrid Viewer branch already contains a native Viewer render path for the InRealm panorama and a first-pass local SL-world visibility policy. Use that implementation as the executable reference and port only the presentation slice into InRealm2.

This does **not** mean copying the full HybridWorld locomotion/runtime. InRealm's current SL-connected product remains a non-walkable panorama presentation. SL Simulator remains authoritative for the real Avatar and all Avatar behavior.

## Verified existing implementation

| Capability | Existing Hybrid Viewer implementation | Reuse status |
|---|---|---|
| Native panorama background | `indra/newview/lldrawpoolwlsky.cpp::renderInRealmPanorama`; uses Viewer texture manager, `gEnvironmentMapProgram`, HDRI/equirectangular sampling and native sky dome | Reuse directly as the rendering reference; the destination PR #27 already contains a corresponding upstream patch |
| Panorama lifecycle gate | `HybridWorldController::isPresentationActive()`, `settings().environment_panorama_path`, `activatePresentation()`, `deactivatePresentation()` | Port the small presentation state/API only; do not port locomotion state |
| Local SL geometry culling | `LLPipeline::updateCull` skips selected world partitions and the separate VO-cache cull when presentation settings request hiding | Reuse as a first-pass implementation, but complete pass coverage and Avatar/attachment classification audit |
| Draw-info/alpha filtering | `LLPipeline::postSort` and related HybridWorld visibility helpers | Inspect and port only the InRealm-safe object visibility predicate; do not copy HybridWorld ownership or world-entity assumptions wholesale |
| Bridge / child prim filtering | `HybridWorldViewerBridge` classifies Viewer objects and bridge groups; unclassifiable bridges are hidden when world hiding is enabled | Reuse only after confirming Avatar-owned bridge and attachment behavior against the InRealm preservation contract |
| Picking | HybridWorld scene picking and SL selection routing coexist in the bridge | Not sufficient proof that every hidden SL world candidate is excluded from native SL picking; retain PR #30 candidate-level audit and implement/test a dedicated filter |
| Independent scene geometry / locomotion | `HybridWorldScene`, character controller, input router, space transform and sync | Do not port for this InRealm phase |

## Key source observations

1. The panorama renderer is already implemented in the Hybrid Viewer sky pool. It loads a local image via `LLViewerTextureList`, binds the Viewer-managed GL texture in the render callback, and uses the native HDRI shader. It returns to normal SL sky rendering when presentation is inactive or the panorama is unavailable.
2. `LLPipeline::updateCull` already has presentation-aware partition exclusions, including a separate VO-cache culling path. This is substantially more than a conceptual design, but it is not proof that every render pass, shadow/reflection/snapshot path, or picking path is covered.
3. The existing code is coupled to `HybridWorldController` settings and lifecycle. InRealm2 should replace that dependency with its narrow `InRealmPresentationController` / `InRealmViewerBridge`, not import HybridWorld's Agent, input, locomotion, scene or multiplayer subsystems.
4. The existing Hybrid Viewer documentation explicitly records that the visibility/picking audit and runtime validation remain pending. Do not mark those areas complete based only on the presence of culling hooks.

## Destination status (InRealm2)

- PR #27 contains the narrow native panorama patch and presentation bridge. Its sky-pool patch is the equivalent native render path, but it has not yet been applied to a full upstream Viewer checkout or Windows-built.
- PR #30 contains a conservative Avatar-preserving visibility/picking policy and source audit. The policy is not yet wired into actual Viewer render and picking call sites.
- PR #31 contains a verified-cache adapter, but it is not yet connected to production Viewer HTTP/session/cache services.
- All three PRs remain Draft/open; none is merged.

## Minimal migration plan

1. **Immediate executable verification:** run the already-built Hybrid Viewer branch/binary against a known local equirectangular test image. Confirm sky replacement, camera rotation, return to SL sky when disabled, and no effect on the real SL Avatar. Do not wait for the InRealm2 patch to recreate this test.
2. **Port the smallest presentation slice:** retain the native sky-pool implementation, but replace HybridWorld controller/settings references with the InRealm2 presentation descriptor and lifecycle bridge.
3. **Port only safe culling behavior:** adapt the verified world-only partition exclusions to the InRealm2 policy. Keep Avatar, attachment, HUD and unknown categories visible. Audit alpha, GLTF/PBR, bridge, shadow, reflection and snapshot passes.
4. **Complete picking independently:** implement candidate-level filtering so skipped world objects do not shorten the ray and farther eligible hits remain discoverable. Preserve Avatar/attachment/HUD paths.
5. **Build and live-test:** apply the InRealm2 patch to the pinned upstream Viewer source, run `git apply --check`, build the Windows Viewer, then test in SL. A standalone policy test or successful patch generation is not a substitute.

## Acceptance checklist for the first InRealm test

- [ ] Login to SL normally using the existing Hybrid Viewer build.
- [ ] Activate panorama presentation with a known local equirectangular image.
- [ ] Panorama renders inside the Viewer sky dome (not an overlay or browser surface).
- [ ] Camera yaw/pitch follows the normal SL Viewer camera.
- [ ] Real SL Avatar, body, worn attachments and HUD remain visible/functional according to the configured policy.
- [ ] Neighboring SL world objects are hidden in the ordinary view.
- [ ] Hidden world objects are not selectable; Avatar/attachment/HUD interactions remain intact.
- [ ] Deactivation, teleport and disconnect restore normal SL rendering and picking.
- [ ] No SL movement, physics, Simulator state, cache or appearance data is transferred to or controlled by InRealm.

## Explicit boundary

This audit authorizes reuse of proven Viewer rendering and presentation code only. It does not authorize importing HybridWorld's walkable world, independent Avatar movement, Agent input interception, simulator packet manipulation, or SL asset transfer into the current InRealm product.


## Exact Hybrid Viewer hook map (source inspected)

The following locations were inspected in the reference branch, not inferred from the architecture:

| Hybrid Viewer source | Existing hook | InRealm2 migration guidance |
|---|---|---|
| `indra/newview/lldrawpoolwlsky.cpp:144-228` | `LLDrawPoolWLSky::renderInRealmPanorama` | Keep this native sky-dome/HDRI implementation as the renderer reference. PR #27 already expresses the narrow equivalent using `InRealmViewerBridge::presentation()`. |
| `indra/newview/lldrawpoolwlsky.cpp:572+` | Early return from `renderDeferred` when panorama renders | Keep replacement limited to the world sky pass; do not alter Avatar draw or camera/Agent state. |
| `indra/newview/pipeline.cpp:2545-2585` | `updateCull` skips selected partitions and separately handles `LLVOCachePartition` | Port the VO-cache exclusion and only positively identified world-only partitions. Do not suppress the whole volume or bridge partition because Avatar attachments can share those paths. |
| `indra/newview/pipeline.cpp:3684` | `postSort` filters each `LLDrawInfo` via `shouldRenderDrawInfo` | This is the key opaque draw-info hook. Preserve `info->mAvatar != nullptr` and classify the associated Viewer object before hiding. |
| `indra/newview/pipeline.cpp:3718` | Alpha groups filtered via `shouldRenderSpatialGroup` | Port group filtering for ordinary alpha world objects. Rigged-alpha groups are currently pushed through a separate branch; keep them until attachment-vs-world rigged classification is proven. |
| `indra/newview/pipeline.cpp:6677+` | `lineSegmentIntersectInWorld` skips selected partitions and post-rejects a returned hit | Do **not** copy the post-hit rejection pattern as-is: rejecting the nearest hit after the ray routine has shortened its endpoint can hide a farther valid hit. Use the candidate-level `LLOctreeIntersect::check` hook identified in PR #30 instead. |
| `indra/newview/hybridworld/hybridworld_viewer_bridge.cpp` | Viewer object classification using Avatar, attachment, HUD and Avatar-ancestor checks | Reuse the classification logic only; remove all HybridWorld ownership/controller dependencies. Never classify as Avatar attachment merely because an object is rigged. |

### Required correction before porting

The Hybrid Viewer implementation is a valuable working reference, but it is not a drop-in InRealm2 patch. In particular, its current world-picking path rejects a hit after the spatial query returns. InRealm2 must filter positively identified world-only candidates before they can become the current nearest hit, and must cover the separate GLTF picking path. The existing Hybrid Viewer culling hooks also do not prove every shadow/reflection/snapshot or GLTF alpha path is filtered.

### Port order

1. Keep PR #27's native sky renderer and narrow presentation controller.
2. Add the Hybrid-derived object classifier to the InRealm bridge, with Avatar body, Avatar ancestor/attachments and HUD preservation.
3. Wire the classifier at the upstream draw-info and alpha-group collection sites, preserving rigged-alpha until safe classification is available.
4. Port VO-cache and known world-only partition exclusions in `updateCull`.
5. Implement candidate-level ordinary and GLTF picking filters as a separate change, then regression-test farther-hit behavior.
