# Viewer render and picking hook audit

## Source baseline

This audit is pinned to upstream `secondlife/viewer` commit
`dafb28b207a4c0f96235a3789f289d5c843025a2`. It records source inspection,
not a claim that the InRealm policy is already wired into the Viewer.

## Findings

| Source location | Verified behavior | InRealm consequence |
|---|---|---|
| `indra/newview/pipeline.cpp:4007` `LLPipeline::renderGeomDeferred` | Iterates draw pools and calls pool prerender/render paths under render-type masks. | A mask can exclude whole render categories, but cannot safely distinguish Avatar attachments from ordinary objects when they share a category. |
| `indra/newview/pipeline.cpp:4146` `LLPipeline::renderGeomPostDeferred` | Iterates draw pools for post-deferred content, including water and alpha-related pools. | Hiding only opaque geometry is incomplete; post-deferred and water passes need explicit coverage. |
| `indra/newview/pipeline.cpp:6838` `LLPipeline::renderObjects` | Sends pass batches to `mSimplePool`, with a separate rigged path. | Static and rigged batch submission are distinct paths; both require policy-aware filtering. |
| `indra/newview/pipeline.cpp:6886` `LLPipeline::renderAlphaObjects` | Walks alpha draw infos and separates rigged from non-rigged content using avatar association. | Alpha and rigged-alpha cannot be assumed to follow the opaque batch path. Preserve avatar-associated draws. |
| `indra/newview/pipeline.cpp:10698` `LLPipeline::renderGroups` | Checks spatial partition drawable type and draw-map pass before rendering groups. | Spatial partition type is a useful early filter for ordinary world partitions, but is not an object-ownership test. |
| `indra/newview/pipeline.cpp:10713` `LLPipeline::renderRiggedGroups` | Uses the same partition and draw-map gating for rigged groups. | Must be audited separately so worn attachments are not removed with world geometry. |
| `indra/newview/pipeline.cpp:10798` `LLPipeline::generateImpostor` | Uses a temporary render-type mask to hide world geometry while generating Avatar impostors; it also clears HUD and particles in the normal branch, then selectively restores HUD for a specific HUD attachment. | This is an Avatar-impostor-only scope, not a general InRealm visibility solution. Reusing its mask wholesale would hide required HUD content. |
| `indra/newview/llselectmgr.cpp:453` `LLSelectMgr::selectObjectOnly`; `:521` `selectObjectAndFamily` | Selection APIs operate on concrete Viewer objects and linksets. | Picking suppression must happen before selection dispatch, not by changing simulator object state or selection permissions. |

## Implementation rules

1. Keep the controller state check outside hot inner loops where possible; inactive state must preserve stock behavior exactly.
2. Prefer filtering at a point where the Viewer still has the concrete `LLViewerObject` / avatar association. Do not infer “Avatar” from rigged status alone.
3. Preserve real Avatar body, worn attachments, HUD, name tags and Avatar shadows. In particular, do not globally clear HUD, particles, or the control-avatar partition without proving that the target content is not user-facing Avatar content.
4. Ordinary world objects may use opaque, alpha, material, GLTF, tree, grass, terrain and water paths. A filter that covers only `PASS_SIMPLE` or only deferred pools is insufficient.
5. Keep selection filtering Viewer-local. Do not send deselect/delete/update messages to the simulator as a side effect of presentation filtering.
6. Do not alter collision, raycast, movement, parcel identity, simulator updates, or object permissions. Visual hiding does not remove SL physics blockers.
7. Unknown classification must not be silently treated as “safe to hide” until its source class is proven to be world geometry. Use a conservative pass-through for unclassified Avatar-adjacent/UI content; fail-closed only at a verified world-object boundary.
8. On presentation exit, failed activation, region/parcel change, teleport and disconnect, restore normal render and picking behavior.

## Required implementation/test matrix

| Area | Required hook | Acceptance test |
|---|---|---|
| Opaque static world | deferred and forward pool submission | Neighboring SL prims disappear; local Avatar remains. |
| Alpha / transparent world | alpha group and alpha draw-info submission | Transparent prims, glass and foliage disappear without breaking hair/clothing alpha. |
| Rigged content | rigged group and rigged alpha paths | Worn hair, clothing, body parts and attachments remain. |
| GLTF/PBR | opaque, alpha-mask, blend and rigged GLTF paths | SL GLTF world content is hidden; Avatar attachments remain. |
| Terrain/water/grass/tree | corresponding partition and pass paths | Environment geometry is hidden without disabling unrelated sky/presentation resources. |
| Picking | mouse hit result before `LLSelectMgr` dispatch | World prims cannot be selected; Avatar, attachment and HUD interactions still work. |
| Lifecycle | controller transitions and region/parcel events | All normal rendering and picking returns immediately on exit or invalidation. |

## Status

This is a source audit and implementation checklist only. The standalone
`InRealmVisibilityPolicy` class is not yet connected to these Viewer call sites.
No full Viewer compile or live Second Life validation is claimed by this document.
