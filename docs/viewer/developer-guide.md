# Browser Viewer Developer Guide

Status: documents the implementation in `web/viewer/index.html` on the Viewer Cloud API branch. This is a guide to the current read-only preview client, not a specification for future native Viewer or world-runtime work.

## 1. Scope and non-goals

The browser Viewer is a small Three.js page that previews one published Scene revision. It currently:
- reads a preview ticket from the final URL path segment;
- requests a preview bootstrap from the configured Cloud API origin;
- loads an optional equirectangular environment image and static glTF/GLB models;
- verifies each downloaded asset against the SHA-256 digest in the bootstrap response before parsing or applying it;
- provides orbit, pan and zoom through Three.js OrbitControls.

It currently does **not** provide Scene authoring/editing, asset upload, avatar rendering, locomotion, collision, physics, multiplayer synchronization, SL inventory access, LSL execution, or an embedded SL Viewer bridge. The owner web page and Cloud API are separate concerns.

## 2. Runtime architecture

The implementation is intentionally a single browser entry point:

| Concern | Current implementation |
|---|---|
| Entry point | `web/viewer/index.html` |
| Rendering | Three.js 0.170.0, WebGLRenderer, ACES filmic tone mapping |
| Camera interaction | Three.js OrbitControls |
| Model loading | GLTFLoader `parseAsync()` on verified in-memory bytes |
| Environment | TextureLoader from a temporary Blob URL, equirectangular mapping |
| Cloud bootstrap | `GET /api/v1/preview/{ticket}` |
| Asset bytes | `GET /api/v1/delivery/assets/{grant}` using absolute Cloud URLs from bootstrap |
| Configuration | `meta[name="inrealm-cloud-api-base"]` |
| Integrity | Web Crypto SHA-256 before use |

Three.js and its addon modules are currently loaded from the import map in the HTML page. There is no separate build/bundler pipeline defined for this page.

## 3. Preview request and render pipeline

1. Cloud receives a visitor at `/preview/{ticket}` and redirects to the separately hosted Viewer at `/preview/{ticket}`.
2. Viewer extracts the final path segment as the ticket. Missing tickets stop initialization.
3. Viewer resolves its Cloud API origin from the `inrealm-cloud-api-base` meta value. An empty value falls back to `location.origin` for same-origin development.
4. Viewer calls `GET {CloudOrigin}/api/v1/preview/{ticket}`.
5. Cloud validates and atomically redeems the one-time preview ticket, re-checks that the Scene remains published and visible, and returns the selected immutable revision's manifest plus short-lived asset-grant URLs.
6. For each referenced environment/model asset, Viewer validates the grant URL, downloads with `redirect: "error"` and `cache: "no-store"`, computes SHA-256, and compares it with the manifest bootstrap digest.
7. Environment image bytes are decoded through a temporary Blob URL. Model bytes are passed directly to `GLTFLoader.parseAsync()`; no untrusted external model URL is loaded.
8. Models are placed using the manifest's position, quaternion rotation and scale arrays. The renderer continuously updates OrbitControls and draws the scene.

The preview ticket is single-use. Asset grant URLs are bearer credentials with a short lifetime (Cloud default: 300 seconds) and may be retried until expiry. Do not log, publish, or persist them as reusable credentials.

## 4. Cloud API contract consumed by this Viewer

The current page consumes only these visitor endpoints:

| Request | Purpose | Important behavior |
|---|---|---|
| `GET /api/v1/preview/{ticket}` | Bootstrap | One-time ticket redemption; returns Scene ID, revision number, title, manifest and asset list |
| `GET /api/v1/delivery/assets/{grant}` | Asset bytes | Short-lived scoped grant; Cloud rechecks gateway, Scene visibility/status, immutable revision/path/digest reference |

Each bootstrap asset entry is expected to include:
- `path`: normalized Scene Pack asset path;
- `sha256`: 64-character hexadecimal digest;
- `url`: absolute Cloud delivery URL;
- `media_type`: response media type.

The Viewer accepts asset URLs only when they resolve to the configured Cloud origin and their path starts with `/api/v1/delivery/assets/`. It rejects URL credentials, query strings, fragments, unexpected origins and redirects. This is defense in depth; authorization remains the Cloud's responsibility.

The owner API, provisioning API and gateway management API are not called by this public preview page. Their credentials must never be added to this HTML or its JavaScript.

Authoritative backend implementation and tests: [inrealm2-cloud](https://github.com/danggiatri6-spec/inrealm2-cloud). The human-readable endpoint/authentication contract is [HTTP API Contract v1](https://github.com/danggiatri6-spec/inrealm2-cloud/blob/migration/backend-import/docs/contracts/http-api-v1.md); the generated machine-readable schema is [OpenAPI v1](https://github.com/danggiatri6-spec/inrealm2-cloud/blob/migration/backend-import/docs/contracts/openapi-v1.json) when the artifact is checked in. Shared format and compatibility references are in [the shared data contract](../contracts/shared-data-contract-v1.md) and [Scene asset delivery contract](../contracts/scene-asset-panorama-delivery-v1.md). If an older contract example differs from the live route/response, treat the Cloud implementation as current behavior and update the contract through review.

## 5. Scene Pack fields currently consumed

The page reads these manifest fields:
- `content.environment.type`: must be `equirectangular` for environment loading;
- `content.environment.image`: asset path for the panorama;
- `content.environment.exposure`: optional positive numeric exposure;
- `content.environment.rotationDegrees`: optional camera starting yaw;
- `content.models[]`: static model records;
- `models[].asset`: asset path;
- `models[].position`: optional three-number position;
- `models[].rotation`: optional four-number quaternion `[x, y, z, w]`;
- `models[].scale`: optional three-number scale.

The Scene Pack v1 contract defines glTF coordinates as right-handed, Y-up, meters. Keep manifest coordinate semantics consistent across authoring tools, pack validation and renderers. The current browser page does not perform a general coordinate-system conversion.

A model's individual loading exception is logged and that model is skipped so remaining models can still render. Bootstrap and environment-loading failures show the full-page preview error state.

## 6. Configuration and deployment

Set the following meta tag in the deployed Viewer HTML:

```html
<meta name="inrealm-cloud-api-base" content="https://api.example.com" />
```

Use an origin only: scheme, host and optional port. Do not include a path, credentials, query or fragment. An HTTPS Viewer requires an HTTPS API origin.

Cloud deployment must configure:
- `INREALM_VIEWER_BASE_URL`: public Viewer origin used by the preview redirect;
- `INREALM_PUBLIC_BASE_URL`: public Cloud API origin used to construct absolute asset-grant URLs;
- `INREALM_CORS_ORIGINS`: exact Viewer origin allowlist.

See [Viewer/Cloud deployment](../integrations/viewer-cloud-deployment.md) for the complete origin and CORS setup. The meta value is public configuration, not a secret.

## 7. Security invariants

Do not weaken these behaviors when changing the Viewer:
- Never put owner, provisioning or gateway credentials in public HTML/JavaScript.
- Never trust the browser to decide whether a Scene is public or whether a visitor is authorized.
- Never fetch arbitrary URLs from a manifest. Fetch only Cloud-issued asset grants.
- Require the grant URL's origin and route to match the configured Cloud API.
- Reject redirects for asset delivery.
- Verify SHA-256 before passing bytes to image or glTF decoders.
- Do not store visitor ticket or asset grant bearer values in localStorage.
- Keep Cloud CORS origins explicit; do not solve cross-origin failures with wildcard origins.
- Do not interpret a failed digest check as a recoverable warning and render the unverified bytes.

The Cloud re-checks publication/visibility and grant scope at redemption/delivery. Revoked gateways invalidate outstanding preview tickets and grants. A client-side URL or hash check is not a replacement for those server-side checks.

## 8. Local development and checks

Serve the repository root with a local static HTTP server so the route `/preview/{ticket}` can be opened. For same-origin development, leave the Cloud API meta value empty and run the Cloud API on the same origin/reverse-proxy path, or set the meta value to the separate local Cloud origin and configure that origin in Cloud CORS.

The current PR workflow performs static assertions against the Viewer configuration and security-sensitive code paths, extracts the module script, and runs `node --check`. It does not launch a browser, contact a live Cloud API, redeem a real ticket, or verify WebGL rendering.

Before calling the deployment integrated, run a real browser test against deployed HTTPS Viewer + Cloud origins and verify:
1. exact-origin CORS preflight and bootstrap request;
2. ticket redemption succeeds once and replay is rejected;
3. all asset URLs use the Cloud origin;
4. environment and model bytes pass digest verification;
5. expired grants and revoked gateways fail closed;
6. cross-origin browser console has no CORS, mixed-content or module-loading errors.

## 9. Extension rules

When adding a feature:
- keep Cloud authorization and persistent state in Cloud; keep the Viewer a least-privilege client;
- update this guide and the shared contract when request/response or manifest semantics change;
- add tests for URL validation, digest verification and failure handling;
- do not introduce avatar/locomotion/multiplayer claims until their runtime, protocol and tests exist;
- prefer a modular architecture only when the implementation actually has independently testable modules. This page is currently a single module script; documentation should not pretend otherwise.
