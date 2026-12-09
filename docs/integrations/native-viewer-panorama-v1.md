# Native SL Viewer Panorama Integration v1

Status: implementation contract for the first native Viewer milestone.

## 1. Product scope

InRealm2 supplies a read-only 360-degree equirectangular environment for the current SL parcel. The panorama is rendered inside the native SL Viewer. It is not an external browser handoff and it is not an enterable InRealm world.

The first milestone is panorama-only. It does not introduce InRealm locomotion, InRealm Avatar transforms, Avatar replication, physics, or editable 3D world entities.

## 2. Authority boundary (must not change)

The Second Life Simulator remains the sole authority for the Avatar and all SL behavior:
- Avatar position, rotation, movement, flying, jumping, sitting, physical state and animation;
- skeleton, shape, skin, clothing, hair, attachments, HUDs and inventory;
- SL object interactions, parcel/region state and all simulator messages.

The InRealm Viewer integration must not create an Avatar controller or transform, alter AgentUpdate, intercept or rewrite movement packets, synthesize simulator updates, or upload/transfer SL cache and appearance assets.

InRealm2 owns only:
- Scene publication and parcel-to-Scene authorization;
- panorama asset delivery and immutable revision metadata;
- local Viewer panorama activation/deactivation;
- local SL world-geometry visibility and picking policy required by the panorama presentation.

Hiding geometry is a client presentation operation only. It must not change Simulator collision, parcel state, object state or server physics. The parcel boundary is evaluated from the Viewer’s current authenticated SL parcel identity; if that identity changes or cannot be verified, the filter fails open and restores normal SL terrain/object visibility.

## 3. Render and visibility rules

When the InRealm panorama is active:
1. Render the authorized equirectangular panorama as the Viewer background.
2. Hide only SL terrain and ordinary SL world objects that are outside the exact parcel currently configured for InRealm.
3. Keep SL terrain and ordinary SL world objects inside the configured InRealm parcel visible as the local connection area.
4. Do not hide SL water, sky, clouds, or other environment layers as part of this parcel filter.
5. Preserve all real SL Avatar bodies, worn attachments, HUD attachments, Avatar-attached Animesh and required name tags in every parcel.
6. Unknown or unclassified objects must pass through and remain visible. Only known ordinary object render types may be parcel-filtered.
7. Do not classify an attachment solely by rigged-mesh state.
8. Preserve normal SL UI, chat, IM, inventory, audio and social behavior unless a separate approved feature explicitly changes it.
9. Picking must use the same parcel filter as rendering: hidden terrain and ordinary objects outside the configured parcel cannot intercept picks; Avatar/HUD/native UI interactions remain available.

When the panorama is inactive, restore the normal SL sky/environment, geometry visibility and picking behavior.

The implementation must use reversible, idempotent activation/deactivation. A failed download, failed decode, digest mismatch, parcel change, region change, teleport, logout or Viewer shutdown must restore normal SL presentation.

## 4. Parcel identity and authorization

A parcel binding must be resolved using a stable identity tuple, not a display name alone:

- grid identifier;
- region UUID and/or region handle;
- parcel local ID (and parcel identity/version where available).

Region name and region corner are diagnostic metadata only. They are not a sufficient authorization key.

The Viewer obtains the current parcel identity from its authenticated SL session. The parcel owner issues a revocable, read-only credential scoped to that exact parcel binding from the Owner console. The Viewer sends that credential and the current grid/region/parcel identity to the InRealm resolver. The credential cannot manage Scenes or resolve another parcel. It expires after 90 days and can be rotated or revoked by disabling the binding. An SL Avatar UUID alone is not proof of InRealm account ownership.

The LSL region gateway is optional presence/notification infrastructure. It is not the authority for the Viewer panorama binding and cannot grant access to private Scene assets.

## 5. Descriptor and asset delivery

A successful resolve response must pin:
- Scene ID and immutable revision number;
- panorama relative asset path;
- SHA-256 and byte size;
- media type;
- rotation and exposure;
- short-lived scoped asset grant.

The Viewer must verify SHA-256 before activating the texture. It must reject arbitrary remote URLs, path traversal, unsupported projection types and oversized responses. Grants are read-only and scoped to one Scene revision and one asset.

The first milestone uses a 2:1 equirectangular image. Unsupported projections must fail closed to the normal SL environment.

## 6. Viewer integration architecture

Keep the feature isolated behind a small native Viewer service:
- `InRealmPanoramaService`: state, authorization result, current binding, grant expiry and lifecycle;
- `InRealmPanoramaFetcher`: HTTPS requests, bounded download, cancellation and digest verification;
- `InRealmPanoramaRenderer`: render-thread texture creation, background draw and restore;
- `InRealmParcelIdentity`: read-only adapter over current SL region and parcel identity;
- `InRealmVisibilityPolicy`: local visibility/picking decisions with safe pass-through defaults.

The service must not depend on HybridWorld locomotion, character controller, space transforms or multiplayer modules. Reuse existing Viewer render infrastructure where practical, but do not reuse any code path that takes ownership of SL Avatar movement or presentation transforms.

All network and file I/O occurs off the render thread. Texture creation, binding and release occur on the render thread. No blocking HTTP request is permitted in the frame loop.

## 7. State machine

- `Disabled`: normal SL rendering.
- `Resolving`: parcel identity is being resolved.
- `Downloading`: authorized panorama is being fetched and verified.
- `Active`: panorama background is rendered.
- `Failed`: normal SL rendering restored; error is available for diagnostics.

Transitions:
- parcel/region change or teleport: invalidate prior grant and return to Resolving;
- logout or Viewer shutdown: cancel requests and release resources;
- expiry: refresh authorization or restore normal SL rendering;
- any failure: restore normal SL rendering, never leave the Viewer with a blank background.

Repeated enter/exit and repeated parcel updates must be safe and idempotent.

## 8. Acceptance tests

- A valid authorized parcel displays its assigned panorama in the native Viewer.
- Changing parcel or region resolves a new binding and never reuses the prior parcel grant.
- Expired, revoked, missing or digest-mismatched assets restore the ordinary SL environment.
- Real SL Avatar, attachments, HUDs and animations remain visible and functional.
- Unknown object categories remain visible.
- Hidden world geometry cannot be picked locally; SL server-side collision and object state remain unchanged.
- Teleport, logout, reconnect and repeated activation/deactivation restore normal SL rendering.
- No SL movement packet, AgentUpdate, Avatar transform or simulator update is changed by the feature.

## 9. Explicitly deferred

- InRealm locomotion or free-roam mode;
- InRealm Avatar representation or replication;
- SL asset/cache export or appearance transfer;
- multiplayer entity editing;
- terrain authoring and static GLB placement inside SL Viewer;
- LSL-triggered automatic browser or Viewer navigation.
