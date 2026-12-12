# Owner Console Developer Guide

Status: documents the current local helper page in `web/owner/index.html`. It is a development console, not a production account-management application.

## 1. Scope

The page currently provides a small set of direct Cloud API operations:
- configure a Cloud API base URL and enter an owner API key;
- list Scenes and create a draft Scene with selectable `private`, `unlisted` or `public` visibility;
- set a Scene's `draft` or `published` status and `private`, `unlisted` or `public` visibility;
- upload a Scene asset to an explicit manifest path and inspect a read-only per-Scene asset inventory with exact immutable revision references;
- author/edit a Scene Pack v1 manifest using structured Scene metadata, equirectangular environment fields and repeatable static GLTF/GLB model rows, with a JSON advanced editor, then create an immutable Scene Revision;
- list immutable revision history, compare two revisions (manifest JSON Pointer paths and asset digests), and restore a selected historical revision by creating a new revision (history is never rewritten);
- create a gateway and display its one-time token;
- list gateways and revoke the selected gateway;
- bind a gateway to the selected Scene, list bindings, enable/disable a selected binding, and delete a selected binding;
- simulate an SL region-presence request using the gateway token and open the returned preview URL.

It does not provide full Scene editing, asset deletion, credential provisioning/revocation, gateway rotation, binding region-identity editing, audit history, or production-grade account/session management. Asset upload and manifest editing are available through the sequential multi-file/structured-form/JSON workflows described below; the structured form is not a visual 3D editor.

## 2. Implementation structure

The page is a single HTML document with inline CSS and JavaScript:
- `#base`: API origin input; requests accept HTTPS origins only, except HTTP loopback (`localhost`, `127.0.0.1`, `[::1]`) for local development. Credentials, paths, query strings and fragments are rejected before any request is sent.
- `#key`: masked owner API key input; blank by default and required before owner API calls.
- `#sceneId`, `#status`, `#visibility`: Scene selection, publication state and visitor visibility.
- `#assetPath`, `#assetFile`: target path and local file for one asset upload.
- `#manifest`: editable Scene Pack v1 JSON submitted to the revision endpoint; the structured editor can apply its supported fields to this JSON or load supported JSON fields back into the form;
- `#formSceneTitle`, `#formSceneDescription`, `#formEnvironmentImage`, `#formEnvironmentRotation`, `#formEnvironmentExposure`, `#formModels`: structured Scene Pack v1 fields and repeatable model rows;
- `#revisionNumber`: historical revision number to restore as a new revision;
- `#compareFromRevision`, `#compareToRevision`: two distinct revision numbers for a read-only comparison.
- `#revisionCompareOutput`: safely rendered comparison summary, with separate Manifest-path, added-asset, removed-asset and changed-asset sections.
- `#gatewayId`, `#gatewayToken`: gateway identity and one-time token returned by creation.
- `#out`: JSON/text result display.
- `runAction()`: disables the initiating button during the operation and displays caught errors.
- `apiFetch()`: centralizes response parsing, non-2xx errors, redirect rejection and a 20-second timeout.
- `headers()`: constructs `X-API-Key` and optional JSON content type.
- `listScenes()`, `createScene()`, `setStatus()`, `uploadAsset()`, `createRevision()`, `createGateway()`, `bindGateway()`, `simulatePresence()`: direct fetch wrappers around the Cloud API.

There is no frontend framework, package manager, bundler, router, shared API client, persistent browser storage, or automated UI test harness in this page today.

## 3. API calls made by the page

| UI action | Request | Credential |
|---|---|---|
| List Scenes | `GET /api/v1/scenes` | `X-API-Key` |
| Create Scene | `POST /api/v1/scenes` | `X-API-Key` |
| Update status/visibility | `PATCH /api/v1/scenes/{id}` | `X-API-Key` |
| List Scene asset inventory | `GET /api/v1/scenes/{id}/assets` | `X-API-Key` |
| Upload asset | `PUT /api/v1/scenes/{id}/assets/{path}` (multipart form field `file`) | `X-API-Key` |
| Create revision | `POST /api/v1/scenes/{id}/revisions` with `{manifest}` | `X-API-Key` |
| List revision history | `GET /api/v1/scenes/{id}/revisions` | `X-API-Key` |
| Compare revisions | `GET /api/v1/scenes/{id}/revisions/{from}/compare/{to}` | `X-API-Key` |
| Restore historical revision | `POST /api/v1/scenes/{id}/revisions/{number}/restore` | `X-API-Key` |
| Create gateway | `POST /api/v1/gateways` | `X-API-Key` |
| List gateways | `GET /api/v1/gateways` | `X-API-Key` |
| Revoke gateway | `POST /api/v1/gateways/{id}/revoke` | `X-API-Key` |
| List bindings | `GET /api/v1/bindings` | `X-API-Key` |
| Enable/disable binding | `PATCH /api/v1/bindings/{id}` with `{enabled}` | `X-API-Key` |
| Delete binding | `DELETE /api/v1/bindings/{id}` | `X-API-Key` |
| Bind gateway | `POST /api/v1/bindings` | `X-API-Key` |
| Simulate presence | `POST /api/v1/sl/region-presence` | `X-InRealm-Gateway` |

The exact request/response schemas are owned by the Cloud backend. Do not infer authorization from UI state; every operation must be authorized by Cloud.

## 4. Credential handling

The page's helper text says the owner key is held only in the page session. The current code does not write it to localStorage or sessionStorage. Do not add persistent storage, analytics, telemetry, URL query parameters or console logging for credentials.

Gateway creation returns the raw gateway token once. The page keeps it in a masked field for local testing; do not treat the helper as a secure secret vault. Treat it as a secret:
- never commit it;
- never paste it into a public issue or screenshot;
- do not reuse it across unrelated test environments;
- revoke it after testing when the environment supports that operation.

This page is served as static JavaScript and is not a secure production credential vault. Use only in a trusted development environment over a trusted connection. Do not embed privileged provisioning keys here.

## 5. Current limitations and known behavior

- The default API base is a local-development URL. No default Owner API key is prefilled; operators must paste a key for each page session.
- The page validates the API base format and protocol before attaching the owner key, but this is only a client-side guardrail: operators must still enter a trusted Cloud origin, and Cloud must continue enforcing authentication, authorization, CORS and TLS.
- The page now has a shared request/error path, 20-second timeout, redirect rejection and per-button busy state. It still has no retry policy, request cancellation UI, or end-to-end browser coverage.
- Binding mutation requires the numeric ID returned by List bindings. Enable/disable affects future SL presence handoffs; it does not invalidate visitor tickets or asset grants already issued. Use Gateway revocation for immediate invalidation of outstanding Gateway-bound access.
- The page does not validate Scene ownership or gateway/Scene association locally; Cloud must enforce both.
- The simulated presence payload uses fixed local test values. It is not an identity assertion for a real SL resident.
- The page calls `window.open` on a successful response; browser popup policy may block it depending on user interaction timing.
- Revision comparison is read-only: the UI renders changed Manifest JSON Pointer paths and added/removed/changed asset entries in separate sections, including before/after SHA-256 values for changed assets. Values from Cloud are inserted as text nodes, not interpreted as HTML. Arrays are treated as a changed containing path rather than semantically reordered.
- Revision restore is not an in-place rollback: Cloud creates a new immutable revision using the historical revision's exact asset-digest snapshot. Restore fails if a historical asset is missing or invalid. The UI requires an explicit confirmation.
- It does not expose owner credential provisioning/revocation, binding region-identity editing, or gateway rotation. Binding enable/disable/delete and Gateway revocation are available from the helper.

### 5.1 Important preview prerequisite

Creating a Scene and changing its status to `published` is not sufficient to make it previewable. Cloud's region-presence flow also requires:
1. at least one immutable Scene Revision (`current_revision >= 1`), created from a valid Scene Pack manifest;
2. Scene visibility set to `unlisted` or `public` (a `private` Scene is never handed off);
3. an enabled Gateway-to-Scene binding that matches the incoming region identity.

The helper now supports sequential multi-file asset upload (up to 100 files with unique names per batch, one Cloud request per file; partial success is reported and the inventory is refreshed afterward), structured Scene Pack v1 editing for Scene metadata/environment/static models, a JSON advanced editor, and revision creation. The structured form validates common client-side constraints (including path prefixes/extensions, numeric vector lengths and unique model IDs), but Cloud remains authoritative and validates the complete manifest and uploaded bytes. This is still a minimal authoring path, not a full visual or 3D editor: users must choose files, set the target asset directory, keep Manifest paths synchronized, and inspect Cloud validation errors. It provides a read-only asset inventory with current Manifest reconciliation and revision references, but not asset deletion or atomic all-or-nothing batch upload, model transform gizmos, live 3D editing, or preview launch from the current Scene revision. Revision comparison is available as a read-only structured diff.

The default manifest references `assets/environment/ocean.jpg`; upload an actual 2:1 equirectangular image to that exact path before creating the revision, or edit both the manifest path and upload path consistently. A manifest may also reference self-contained GLB/glTF model assets under `assets/models/`. Revision creation validates the manifest and confirms every referenced asset exists; GLB/glTF model bytes are additionally validated at publish time. Publishing remains a separate status operation, and preview still requires `unlisted` or `public` visibility plus an enabled matching binding.

The helper creates its binding with `region_name: "Local"` and an empty `region_corner`, then simulates presence with the same region name and a test corner. In Cloud's current matcher, an empty binding field is a wildcard; a populated field must match the request. This local test setup must not be mistaken for a production SL region identity configuration.

## 6. Extension guidance

Before turning this helper into a production owner application:
1. define an explicit login/session and credential lifecycle; never ship a shared default key;
2. move API access into a small tested client module with a single configured HTTPS origin;
3. add typed request/response schemas generated or checked against Cloud OpenAPI;
4. handle non-2xx responses, timeouts, cancellation and retryable errors consistently;
5. add preview launch, multi-file upload and richer asset validation workflows without exposing storage internals; keep destructive asset retention/deletion out of scope until revision-reference and quota reclamation semantics are designed;
6. add gateway revoke/rotate and binding inspection/region-identity editing flows;
7. add accessibility, responsive UI, confirmation for destructive/publication actions and automated browser tests;
8. document and test CSRF/CORS/authentication decisions before using cookies or credentialed cross-origin requests.

Keep the Owner Console separate from the public visitor Viewer. Owner credentials must never be passed to the Viewer or embedded in preview links.


### Read-only object integrity audit

After loading a Scene's asset inventory, set the integrity-audit offset (initially 0) and choose **Audit next 50 referenced blobs**. Cloud reads and hashes the actual stored bytes for up to 50 distinct digests referenced by this Scene's uploads or immutable revisions. The result shows verified, missing, corrupt or unavailable status, plus each digest's paths and referencing revision numbers. The offset advances automatically for the next page. The endpoint is Owner-authenticated, Scene-owner scoped and rate limited. It performs no database or object-store writes and never deletes objects. An unavailable result means the storage provider could not be checked; it is not proof that the object is missing. If an object is missing or corrupt, use the separate immutable asset repair panel below with the exact original bytes.


### Immutable asset repair

The **Repair one immutable revision asset** panel is a manual, explicit recovery action. Copy the asset path and SHA-256 from an audit/inventory report, select the historical Revision number that references that exact path+digest, and provide the original bytes. Cloud rejects the request unless the authenticated Owner owns the Scene and the tuple exists in that immutable revision. The uploaded file must match both the historical byte size and SHA-256. Cloud writes under the digest lock, reads the object back, then the console reruns the integrity audit and refreshes the inventory.

Repair does not edit or recreate a revision, change Asset/RevisionAsset metadata, or alter quota records. It cannot be used to replace an asset with visually similar or modified content. If the original bytes cannot be reproduced exactly, the object cannot be repaired through this workflow. No delete action is available.
