# Native Second Life Viewer Presentation and Avatar Authority Contract

Status: implementation contract for the first SL-connected InRealm presentation milestone.
Owner repository: inrealm2.
Reference source: danggiatri6-spec/sl-hybrid-viewer, branch feature/inrealm-native-render-pipeline.
Product mode: SL-connected, non-enterable environmental presentation.

## 1. Product invariant

**The Avatar exists and behaves only on real Second Life land, under the Second Life simulator and normal SL Viewer systems.**

This invariant applies to every feature, code path, test, and future workstream. It is not a configurable preference.

The SL simulator remains the sole authority for:
- Avatar position, rotation, region/parcel presence and movement.
- Walking, running, flying, jumping, sitting, collision and physics.
- Animation state, AO behavior, skeleton/rig state and appearance.
- Wearables, attachments, HUDs, inventory and object interactions.
- SL network messages, simulator updates and authoritative object state.

InRealm must never:
- Create, clone, spawn, transfer or independently simulate an Avatar.
- Introduce an InRealm transform or locomotion controller for the SL Avatar.
- Intercept, suppress, synthesize or rewrite SL movement/input packets or simulator updates.
- Upload, copy or extract SL cache/appearance/attachment assets as a prerequisite for presentation.
- Change the SL parcel/region location or simulator-side state when presentation starts or stops.

If Avatar rendering is enabled, it is the live SL Avatar rendered from normal Viewer/Simulator state at its real SL transform. Its animation and attachments remain driven by SL.

## 2. What InRealm changes

InRealm changes the local visual environment presented by the Viewer:
- Draw an authorized 360-degree environment panorama in the native Viewer render pipeline.
- Optionally draw static Scene Pack geometry as visual set dressing in a later milestone.
- Hide configured neighboring SL world geometry from the presentation camera.
- Keep picking consistent with the local visibility policy so hidden neighboring geometry does not appear selectable or obstruct presentation UI.

These are client-side presentation operations only. They do not delete SL objects, change permissions, change physics, or alter what the SL simulator believes exists.

Important distinction: a locally hidden object may still physically exist and affect normal SL simulation. InRealm must not claim that the user has entered another physical world.

## 3. Rendering and Avatar separation

The native Viewer module may own:
- Scene presentation state and authorized asset handles.
- Panorama orientation/exposure settings.
- Render-pass scheduling, local depth/compositing and GL resource lifecycle.
- A visibility classifier for SL world drawables and local picking.
- Explicit preservation policy for live Avatar body, worn attachments, HUD and name tags.

It must not own:
- Avatar world transform or movement controller.
- SL camera control/input routing.
- Avatar skeleton, animation graph, appearance or attachment lifecycle.
- SL agent update packets or simulator synchronization.

The Viewer camera remains the normal SL Viewer camera. The panorama is infinitely distant: camera translation does not cause parallax; camera orientation and FOV remain native. The InRealm module does not create an independent Avatar camera.

## 4. Region and parcel binding lifecycle

1. The SL LSL Gateway reports region/parcel presence and the configured binding identity to InRealm2. LSL is not a local Viewer render-control channel.
2. The Viewer independently authenticates its own session and requests an authorized presentation descriptor for its current SL region/parcel context.
3. The backend validates binding, entitlement and session scope, then returns a short-lived descriptor and scoped asset references.
4. The Viewer loads assets asynchronously and enables presentation only when the required environment resource is ready.
5. On teleport, region crossing, parcel/binding mismatch, logout, disconnect, expiry, explicit exit or load failure, presentation is disabled or re-authorized. Normal SL rendering and Avatar behavior continue without interruption.

Do not assume that an LSL script can silently force local Viewer rendering. Do not use llLoadURL as the native rendering transport.

## 5. Required state model

Presentation lifecycle is separate from HybridWorld locomotion:
- Disabled
- ResolvingBinding
- Authenticating
- LoadingAssets
- Active
- Exiting
- Failed

No state in this machine changes Avatar state. State transitions may only affect local environment rendering and associated scoped asset resources.

## 6. SL geometry visibility policy

The initial policy should preserve the live Avatar and its worn attachments while hiding configured neighboring world geometry. HUD and name-tag behavior must be explicit.

The filter must be applied consistently to:
- Opaque, alpha, fullbright, bump, PBR/glTF and bridge/child drawable paths.
- Terrain, water, grass, trees and VO cache.
- Shadow, reflection, probe, snapshot and auxiliary camera paths (or explicitly disable unsupported passes).
- Picking/raycast paths, without globally disabling genuine SL interactions.

Unknown world-object ownership must fail closed only for presentation rendering when hide-world-objects is enabled. Avatar-owned content must remain correctly classified. This policy is not permission to hide or suppress simulator updates.

Exit, teleport, region change, disconnect and failure must restore ordinary SL rendering and picking.

## 7. Repository and parallel workstream rules

InRealm2 is the product source of truth. Viewer implementation intended for this product must be tracked in this repository under integrations/secondlife/viewer/ (or a clearly versioned patch directory), with source provenance and upstream commit SHA recorded.

The sl-hybrid-viewer repository is a reference/source repository for porting proven native render hooks. Do not make the InRealm2 product depend on undocumented local changes in that repository.

Parallel workstreams:
- Viewer native port: panorama render pass, Viewer texture/shader integration, camera alignment and GL lifecycle. No Avatar or locomotion changes.
- Viewer visibility audit: SL drawable partitions, bridge/child objects, shadows, reflections, snapshots and picking. Preserve live Avatar/attachments per policy.
- Backend API: region/parcel binding lookup, Viewer session authentication, scoped presentation descriptor and short-lived asset delivery.
- SL gateway: report presence/binding only; no camera or rendering control; no silent navigation assumptions.
- Integration/security tests: assert the Avatar authority invariant across enter/exit/teleport/region-crossing/disconnect/failure and verify no SL movement packet behavior is changed.

Avoid concurrent edits to the same files. Each workstream uses its own branch and PR. Cross-workstream API changes require a documented contract update before implementation diverges.

## 8. Acceptance tests

- Starting InRealm presentation does not change SL Avatar position, rotation, region, parcel or simulator presence.
- Walking, running, flying, sitting and normal SL controls continue to be processed by the SL Viewer/Simulator exactly as before.
- SL animation, AO, appearance, wearables, attachments and HUD remain SL-owned and are not re-created by InRealm.
- No InRealm Avatar entity, transform, locomotion or avatar-sync message is created.
- The panorama follows the existing Viewer camera orientation/FOV and has no translation parallax.
- Configured neighboring SL geometry is hidden in all supported render passes and cannot be picked through the presentation filter.
- Hiding geometry does not delete objects, change permissions, or alter simulator-side collision/physics.
- Teleport, region crossing, logout, disconnect, backend failure and asset failure restore ordinary SL rendering without Avatar movement or state loss.
- Normal SL rendering and all Avatar behaviors are unchanged when presentation is disabled.

## 9. Explicit non-goals

- Entering or walking around inside an InRealm Scene.
- InRealm Avatar simulation, multiplayer Avatar synchronization or IK/animation replication.
- Replacing the SL simulator or SL physics.
- Replacing SL land/parcel identity with an InRealm world coordinate.
- Uploading SL cache or Avatar assets into InRealm.
- Browser overlays or MOAP as the product render path.
