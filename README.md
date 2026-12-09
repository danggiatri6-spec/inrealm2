# InRealm2

InRealm2 is a Scene creation, packaging, management, and Second Life-native environment presentation platform. A Scene is a visual environment, not an enterable virtual space.

## Initial product scope

- Create and edit a Scene.
- Save and export a Scene as a portable Scene Pack.
- Preview a Scene in a web viewer (orbit, pan, zoom).
- Manage, share, claim, and authorize Scene Packs.
- Bind Second Life regions/parcels to InRealm Scenes.
- Render the bound InRealm environment inside the native Second Life Viewer render pipeline.

## Non-negotiable Avatar boundary

**All Avatar behavior remains exclusively on real Second Life land and under the Second Life simulator/Viewer authority.**

- The SL simulator remains authoritative for Avatar position, movement, flying, physics, collision, animation, appearance, attachments, inventory, interactions, and network state.
- An InRealm Scene is not an Avatar destination. No Avatar is transferred, spawned, simulated, or synchronized inside InRealm.
- InRealm does not own or modify Avatar transforms, locomotion/input, animation state, appearance, attachments, inventory, or SL protocol traffic.
- Entering, leaving, loading, or failing an InRealm presentation must not move the Avatar or change SL land/parcel presence.
- If Avatar rendering is enabled in the InRealm view, it is the same live SL Avatar rendered by the Viewer from SL state. It is not an InRealm Avatar.
- SL interactions continue to target real SL objects on real SL land. Hidden neighboring SL geometry must not remain pickable or block input; this is a rendering/picking policy only and must not change simulator-side behavior.

## Viewer integration

The product renderer is a native module in the Second Life Viewer, using its active camera, graphics context, render loop, and depth pipeline. A desktop overlay or web page painted on a prim is not the final integration.

The Viewer renders the InRealm environment as a visual background/presentation layer while SL remains the only live world simulation. The first milestone is a 360-degree panorama; optional static Scene geometry may follow. No InRealm locomotion, collision, physics, or multiplayer Avatar simulation is in scope.

The sl-hybrid-viewer repository is a source/reference repository for porting and adapting the proven native rendering hooks. The InRealm2 repository is the product integration/control-plane source of truth. Viewer-specific code intended for this product must be tracked here (for example under integrations/secondlife/viewer/) and synchronized upstream through a clearly documented patch/branch process.

## Architecture boundary

- **SL LSL Gateway:** region/parcel presence and binding signals only. It cannot read the local Viewer camera or directly control local rendering.
- **InRealm2 API:** owns Scene metadata, authorization, region/parcel binding, Viewer bootstrap/session, and asset delivery.
- **SL Viewer native module:** authenticates/fetches the authorized presentation descriptor, renders the environment, and applies the local visibility/picking policy without taking over Avatar simulation.
- **Web Scene Viewer:** independent authoring/preview surface; it is not the SL in-world renderer.
- **Scene Pack:** portable scene manifest and assets, independent of SL Viewer internals.

## Security baseline

- Never request or store a user's SL password.
- Treat an SL UUID as an external identity identifier, not proof of account ownership by itself.
- Authenticate gateways with a revocable per-gateway credential; do not embed a shared platform secret in public LSL source.
- Authenticate the native Viewer session separately from the public LSL gateway.
- Issue short-lived, scoped Viewer presentation sessions and asset URLs. Do not expose private Scene storage credentials to LSL or the Viewer.
- Rate-limit presence/session requests and prevent duplicate activation.
- Respect parcel/region script permissions and SL simulator authority.

## Current implementation status

- Product boundary, SL integration contract, and shared Scene Pack/API v1 contract are documented.
- Scene Pack v1 manifest schema, safe ZIP import/export, Save As identity handling, unit tests, and CI validation are merged.
- LSL region gateway prototype exists; hardened request lifecycle and retry handling are under review.
- Backend Scene API, gateway credential/binding management, and preview-ticket service are in review.
- Three.js web Scene Viewer scaffold is in review.
- Native Viewer rendering is being ported from sl-hybrid-viewer; the Viewer build and Windows in-viewer validation are not yet complete.
- Full cross-service security/integration audit remains outstanding.
