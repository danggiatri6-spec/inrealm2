# InRealm2 documentation

This repository currently contains the Scene Pack v1 contract, shared data contract, SL region-presence integration notes, and the separately hosted Viewer deployment note. The Cloud repository is the authoritative home for backend implementation and operational runbooks.

## Start here

| Audience | Document | Purpose |
|---|---|---|
| All contributors | [Shared data contract](contracts/shared-data-contract-v1.md) | Product boundary, Scene Pack v1, common data model and compatibility policy |
| Viewer contributors | [Viewer developer guide](viewer/developer-guide.md) | Current browser Viewer architecture, loading pipeline, security invariants and local checks |
| Owner UI contributors | [Owner Console guide](development/owner-console-guide.md) | Current local helper UI, API calls, credential handling and limitations |
| Operators | [Viewer/Cloud deployment](integrations/viewer-cloud-deployment.md) | Separate-origin deployment, CORS and public URL configuration |
| SL integration | [SL region presence API](integrations/sl-region-presence-api-v1.md) | LSL gateway handoff |
| API / asset pipeline | [Scene asset delivery contract](contracts/scene-asset-panorama-delivery-v1.md) | Immutable revision and scoped asset delivery expectations |

## API reference

The implementation-aligned endpoint, authentication, request/response and error contract is maintained in the Cloud repository: [HTTP API Contract v1](https://github.com/danggiatri6-spec/inrealm2-cloud/blob/migration/backend-import/docs/contracts/http-api-v1.md). The Cloud route handlers and schemas remain authoritative for live behavior.

## Backend development

The backend developer guide is maintained in the separate Cloud repository: [Cloud backend developer guide](https://github.com/danggiatri6-spec/inrealm2-cloud/blob/migration/backend-import/docs/development/backend-developer-guide.md). The Cloud migration PR is still under review.

## Repository boundaries

- `inrealm2`: Scene Pack format, shared contracts, browser Viewer and SL integration client artifacts. The Viewer is a client; it must not contain backend secrets or become the authority for ownership/visibility.
- [`inrealm2-cloud`](https://github.com/danggiatri6-spec/inrealm2-cloud): FastAPI service, persistence, authorization, upload/delivery, gateway credentials, migrations, storage and operations.
- The Cloud repository's API implementation and tests are authoritative for implemented endpoint behavior. Shared contract documents describe compatibility intent; where a contract and implementation differ, record the discrepancy and resolve it explicitly rather than silently guessing.

## Current capability boundary

The browser page under `web/viewer/` is a read-only Three.js preview. It consumes a one-time preview ticket, loads the returned manifest and short-lived asset grants, verifies asset SHA-256 values, and renders equirectangular environment imagery and static glTF models. It is not the native SL Viewer, a world editor, a locomotion/physics runtime, or a multiplayer client.

## Documentation maintenance

Update the relevant document in the same pull request as a behavior or contract change. Mark planned features as planned; do not describe them as implemented until code and tests exist. Record unresolved integration or production acceptance work in the relevant guide and PR description.
