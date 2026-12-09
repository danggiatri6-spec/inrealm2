# InRealm2

InRealm2 is a single product repository for the Scene authoring/management platform, backend services, web presentation, Second Life integration, and native Viewer presentation.

A Scene is currently a **presentation-only environment**. The initial SL experience is a 360-degree panorama associated with a real SL parcel; it is not an enterable InRealm world.

## Monorepo layout

- `backend/` — API, persistence, identity/session integration seams, SL bindings, Scene delivery.
- `web/` — browser-based Scene preview and, in the next workstream, owner/creator management UI.
- `packages/scene_pack/` — canonical Scene Pack validation and import/export.
- `schemas/` and `examples/` — versioned data contracts and fixtures.
- `integrations/secondlife/lsl/` — region-side presence gateway. It reports presence only.
- `integrations/secondlife/viewer/` — native Viewer presentation lifecycle and render integration.
- `docs/` — API, security, architecture and integration contracts.
- `tests/` — backend, Scene Pack, web, Viewer and cross-service tests.

All frontend and backend product work is developed, reviewed, tested and released from this repository. The separate `inrealm` repository is a reference for established backend patterns only; it is not a runtime dependency or a place for new InRealm2 feature commits. `sl-hybrid-viewer` is a source reference for narrowly ported native rendering code, not the product source of truth.

## Hard Second Life Avatar authority invariant

Every Avatar behavior remains on real Second Life land and under the normal SL Simulator and SL Viewer:

- transform, movement, rotation, flying, sitting, animation and appearance;
- skin, clothing, hair, body, attachments, HUD, inventory and interactions;
- collision/physics, region/parcel identity and simulator updates.

InRealm2 MUST NOT create an InRealm Avatar, Avatar transform, locomotion or physics controller; copy/transfer SL cache or appearance assets; or intercept, suppress, synthesize or rewrite SL input/movement packets or simulator updates.

The Viewer integration may change only local environment presentation and the associated local visibility/picking policy. It must fail closed to normal SL rendering on errors, teleport, region/parcel changes, exit or disconnect.

## Initial SL presentation behavior

- A parcel binding selects a 360-degree panorama presentation.
- The panorama follows the normal SL Viewer camera orientation and field of view; it has no translation parallax.
- The panorama is visual-only. Avatar movement, collision, object interaction and all world state remain ordinary SL.
- Neighboring SL geometry may be hidden locally while presentation is active, but this never changes simulator-side objects or physics.
- The LSL gateway is a presence/lifecycle signal only. The authenticated Viewer independently resolves the current region and parcel binding; gateway presence is never authorization.

## Development and validation

Run backend tests:

```bash
python -m pip install -r backend/requirements.txt
python -m pytest tests/backend tests/scene_pack
```

Run the web viewer:

```bash
cd web
npm ci
npm run dev
```

Build the web viewer with `npm run build`. Viewer lifecycle tests are standalone C++14 tests; a Windows SL Viewer build and an in-viewer Second Life regression test are separate required gates.

## Current limitations

- The FastAPI + SQLite backend is a development prototype, not horizontally scalable production storage.
- Owner auth currently uses a development token map. Production identity/session integration is pending.
- Scene preview bootstrap does not yet constitute secure immutable asset delivery.
- Exact parcel UUID-based panorama binding and authenticated metadata resolution are implemented in the prototype; immutable asset grants, trusted-origin delivery and entitlement-aware descriptor issuance remain outstanding.
- Native Viewer lifecycle scaffolding exists, but panorama rendering is not yet wired into the SL render graph.
- The web application currently provides a read-only preview and cube smoke test; creator/owner management screens are pending.

See [Unified architecture](docs/architecture/unified-inrealm2-platform-v1.md), [Shared Data Contract v1](docs/contracts/shared-data-contract-v1.md), and [Backend API v1](docs/backend-api-v1.md).
