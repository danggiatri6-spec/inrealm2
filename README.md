# InRealm2

InRealm2 is initially a lightweight Scene creation, packaging, preview, and management platform. A Scene is a viewable 3D composition, not an enterable virtual space.

## Initial product scope

- Create and edit a Scene.
- Save and export a Scene as a portable Scene Pack.
- Preview a Scene in a web viewer (orbit, pan, zoom).
- Manage, share, claim, and authorize Scene Packs.
- Connect Second Life regions to InRealm2 through an in-world LSL gateway.

## Shared implementation contract

The cross-workstream Scene Pack, API, coordinate, preview-ticket, and security contract is defined in [Shared Data Contract v1](docs/contracts/shared-data-contract-v1.md). All implementation branches must follow this contract or propose a versioned change before diverging.

## Explicit non-goals for the initial release

- No avatar entry into an InRealm Scene.
- No avatar locomotion, collision, or physics simulation.
- No multiplayer Scene simulation or real-time avatar synchronization.
- No modification or fork requirement for the Second Life Viewer.
- No requirement to transfer Second Life inventory or assets to InRealm.

## Second Life integration

The initial SL integration is a region-side LSL connector. It detects avatars present in a configured region, requests the corresponding Scene landing URL from the InRealm2 backend, and asks the SL Viewer to open that URL with `llLoadURL`.

**Viewer limitation:** LSL cannot silently force a viewer to open an external browser or web page. `llLoadURL` presents a viewer confirmation prompt; each visitor decides whether to open it. The connector must not claim that opening is automatic or guaranteed.

## Architecture boundary

- **SL LSL Gateway:** region presence detection and outbound HTTPS requests only.
- **InRealm2 API:** validates the gateway, maps region identifiers to published Scenes, and issues short-lived visitor links.
- **Web Scene Viewer:** displays the selected Scene as a non-enterable 3D preview.
- **Scene Pack:** portable scene manifest and assets, independent of SL Viewer internals.

## Security baseline

- Never request or store a user's SL password.
- Treat an SL UUID as an external identity identifier, not proof of account ownership by itself.
- Authenticate gateways with a revocable per-gateway credential; do not embed a shared platform secret in public LSL source.
- Issue short-lived, scoped visitor URLs. Do not expose private Scene storage credentials to LSL.
- Rate-limit requests and avoid repeatedly prompting the same visitor.
- Respect parcel/region script permissions and visitor choice.

## Current implementation status

- Product boundary, SL integration contract, and shared Scene Pack/API v1 contract are documented.
- Scene Pack v1 manifest schema, safe ZIP import/export, Save As identity handling, unit tests, and CI validation are merged.
- LSL region gateway prototype exists; hardened request lifecycle and retry/prompt handling are under review.
- Backend Scene API, gateway credential/binding management, and preview-ticket service are in review.
- Three.js web Scene Viewer scaffold is in review; end-to-end asset delivery is not yet connected.
- Full cross-service security/integration audit remains outstanding.
