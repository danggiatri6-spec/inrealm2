# Viewer render and picking hook audit

## Source baseline

This audit is pinned to upstream `secondlife/viewer` commit
`dafb28b207a4c0f96235a3789f289d5c843025a2`. It records source inspection,
not a claim that the InRealm policy is already wired into the Viewer.

## Verified render paths

| Source location | Verified behavior | InRealm consequence |
|---|---|---|
| `indra/newview/pipeline.cpp:4007` `LLPipeline::renderGeomDeferred` | Iterates draw pools and calls pool prerender/render paths under render-type masks. | A mask can exclude whole render categories, but cannot safely distinguish Avatar attachments from ordinary objects when they share a category. |
| `indra/newview/pipeline.cpp:4146` `LLPipeline::renderGeomPostDeferred` | Iterates pools for post-deferred content, including alpha and water passes. | Hiding only opaque geometry is incomplete; post-deferred and water passes need explicit coverage. |
| `indra/newview/pipeline.cpp:6838` `LLPipeline::renderObjects` | Sends batches to `mSimplePool`, with a separate rigged path. | Static and rigged batch submission are distinct paths; this function has only a render-pass type, not a concrete object for ownership classification. |
| `indra/newview/pipeline.cpp` `LLPipeline::renderGLTFObjects` | Sends opaque GLTF batches through separate pushGLTFBatches / pushRiggedGLTFBatches calls and invokes GLTFSceneManager rendering. | Legacy volume batches alone do not cover PBR/GLTF. |
| `indra/newview/pipeline.cpp` `LLPipeline::renderAlphaObjects` | Iterates the alpha render map and distinguishes rigged draw info using `pparams->mAvatar != nullptr`; GLTF alpha has separate push paths. | Alpha and rigged-alpha need their own coverage. Do not classify all rigged content as Avatar or all non-rigged content as world geometry. |
| `indra/newview/pipeline.cpp:10698` `LLPipeline::renderGroups` | Checks spatial partition drawable type and draw-map pass before rendering groups. | Partition drawable type is a useful early boundary, but must be mapped to concrete partition classes before suppressing it. |
| `indra/newview/pipeline.cpp:10713` `LLPipeline::renderRiggedGroups` | Uses the same partition and draw-map gating for rigged groups. | Must be audited separately so worn attachments are not removed with world geometry. |
| `indra/newview/pipeline.cpp:10798` `LLPipeline::generateImpostor` | Uses a temporary render-type mask to hide world geometry while generating Avatar impostors; it also clears HUD and particles in the normal branch, then selectively restores HUD for a specific HUD attachment. | This is an Avatar-impostor-only scope, not a general InRealm visibility solution. Reusing its mask wholesale would hide required HUD content. |

## Verified picking path

The upstream implementation of `LLPipeline::lineSegmentIntersectInWorld`
was inspected directly. Its signature returns one `LLViewerObject*` and
accepts output pointers for face, GLTF node/primitive, intersection, UV,
normal and tangent data.

- It iterates every region and a fixed set of spatial partitions: volume,
  bridge, avatar (explicitly commented as being used for attachments),
  control-avatar, terrain, tree and grass.
- A partition is queried only when `hasRenderType(part->mDrawableType)`
  succeeds. The partition's `lineSegmentIntersect` returns its nearest hit
  for the current ray segment; the caller shortens the ray endpoint to that
  hit before testing later partitions.
- It then performs a separate Avatar-partition intersection pass to apply an
  attachment-over-Avatar hit priority rule, with a 0.1m override threshold.
  This pass must remain intact for normal SL Avatar/attachment interactions.
- HUD picking is a separate `lineSegmentIntersectInHUD` path. It temporarily
  toggles the HUD render type on when needed and queries the HUD partition.
- After the spatial-partition loops, the function performs a separate
  `LL::GLTFSceneManager::instance().lineSegmentIntersect(...)` query. This
  GLTF hit can replace the previously selected drawable. A partition-only
  filter therefore does not fully filter GLTF picking.
- The function finally writes GLTF node/primitive and intersection outputs
  and returns the selected drawable's Viewer object. Any new filter must keep
  these output values coherent with the actual returned hit.


### Concrete candidate-level hook located

In the pinned upstream `indra/newview/llspatialpartition.cpp`,
`LLOctreeIntersect::check(LLViewerOctreeEntry*)` is the concrete ordinary
spatial-partition candidate hook:

1. It obtains the candidate `LLDrawable` and rejects null/invisible or
   render-mask-excluded candidates.
2. It resolves `LLViewerObject* vobj = drawable->getVObj()`.
3. It performs click-action checks and then the object's ray intersection.
4. Only after a successful object intersection does it assign
   `mEnd = intersection` and `mHit = vobj->mDrawable`.

The safe insertion point for an InRealm predicate is after resolving a
non-null `vobj` and before click-action/ray-intersection processing. A
positively identified world-only candidate can then be skipped without
shortening `mEnd`, allowing the octree traversal to continue to a farther
eligible object. The Avatar branch calls
`lineSegmentIntersectRiggedAttachments`; it must remain untouched for
Avatar and worn-attachment picking.

This is a verified hook location, not yet an applied upstream patch. Before
implementation, the predicate still needs a proven classification source:
the base `LLViewerObject::getPartitionType()` returns
`PARTITION_NONE`, so it cannot be treated as a universal classifier.
Classification must use the actual spatial partition / concrete object
semantics and explicitly preserve Avatar attachment paths. The separate
GLTFSceneManager query still requires its own candidate-level policy.

### Critical implementation constraint

Do not call the existing intersection routine, reject its returned object,
and then return null: that would discard a potentially valid farther hit
behind the rejected object. Do not merely clear a broad render-type bit:
the same category may participate in Avatar/attachment or other required
interaction paths.

A correct filter must run while individual hit candidates are being
considered, so a rejected world object does not shorten the ray and the
search can continue to the next eligible candidate. The GLTFSceneManager
path needs equivalent candidate-level behavior or an explicitly verified
way to exclude only world GLTF candidates. This requires a narrow upstream
Viewer hook, not a post-selection workaround.

The selection manager is not the right first filtering point:
`LLSelectMgr::selectObjectOnly` sends an `ObjectSelect` simulator message
after local selection. The world ray intersection should reject the unwanted
hit before selection dispatch; do not simulate selection denial by mutating
simulator state or permissions.

## Render-type mask caveat

`pipeline.h` defines `LLRenderTypeMask` with a mixture of draw-pool types
and render-pass aliases (including static, rigged and GLTF passes). Do not
clear broad pool/pass masks merely because their names sound like “world
geometry”. The exact partition-to-drawable-type mapping and attachment routing
must be verified before choosing mask bits. In particular,
`RENDER_TYPE_CONTROL_AV` is documented as Animesh and must not be confused
with the normal Avatar attachment partition. The partition construction order
in `LLViewerRegion` is not itself proof of each partition's drawable mask.

## Implementation rules

1. Keep the controller state check outside hot inner loops where possible;
   inactive state must preserve stock behavior exactly.
2. Prefer filtering at a point where the Viewer still has the concrete
   `LLViewerObject`, Avatar association or spatial partition.
3. Preserve real Avatar body, worn attachments, HUD, name tags and Avatar
   shadows. Do not infer Avatar ownership from rigged status alone.
4. Ordinary world objects may use opaque, alpha, material, GLTF, tree, grass,
   terrain and water paths. A filter that covers only `PASS_SIMPLE` or only
   deferred pools is insufficient.
5. Keep selection filtering Viewer-local and before selection dispatch. Do not
   send deselect/delete/update messages to the simulator as a side effect of
   presentation filtering.
6. Do not alter collision, raycast physics, movement, parcel identity,
   simulator updates, or object permissions. Visual hiding does not remove
   SL physics blockers.
7. Unknown classification must pass through until its source class is proven
   to be world geometry. Fail-closed only at a verified world-only boundary.
8. On presentation exit, failed activation, region/parcel change, teleport
   and disconnect, restore normal render and picking behavior.

## Required implementation/test matrix

| Area | Required hook | Acceptance test |
|---|---|---|
| Opaque static world | deferred and forward pool submission | Neighboring SL prims disappear; local Avatar remains. |
| Alpha / transparent world | alpha group and alpha draw-info submission | Transparent prims, glass and foliage disappear without breaking hair/clothing alpha. |
| Rigged content | rigged group and rigged alpha paths | Worn hair, clothing, body parts and attachments remain. |
| GLTF/PBR | opaque, alpha-mask, blend and rigged GLTF paths | SL GLTF world content is hidden; Avatar attachments remain. |
| Terrain/water/grass/tree | corresponding partition and pass paths | Environment geometry is hidden without disabling unrelated sky/presentation resources. |
| Picking | candidate-level world hit filtering, GLTF candidate filtering, and preservation of separate Avatar/HUD paths | World prims cannot be selected; eligible farther objects, Avatar, attachment and HUD interactions still work. |
| Lifecycle | controller transitions and region/parcel events | All normal rendering and picking returns immediately on exit or invalidation. |

## Status

This is a source audit and implementation checklist only. The standalone
`InRealmVisibilityPolicy` class is not yet connected to these Viewer call sites.
No full Viewer compile or live Second Life validation is claimed by this document.
