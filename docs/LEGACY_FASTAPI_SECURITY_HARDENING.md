# Legacy FastAPI hardening and migration boundary

This document records the hardening applied to the transitional FastAPI service. The Go platform remains the target authoritative backend; these changes keep the existing Scene Pack authoring and compatibility routes safe during migration.

## Applied protections

- Asset upload reads the spooled multipart file in bounded 1 MiB chunks, computes SHA-256 incrementally, enforces the configured asset limit while reading, and atomically places the completed digest file in content-addressed storage.
- Asset delivery uses FileResponse over the content-addressed file path. The API no longer reads the entire object into Python memory before responding. SHA-256 and asset-path response headers remain present.
- Preview tickets are consumed through a conditional database update requiring redeemed=false and a non-expired ticket. A second redemption is rejected. Grant creation and ticket consumption are committed in one transaction.
- SL presence resolves a binding using normalized region name and region corner, in addition to the gateway ID. Ambiguous multiple active mappings return 409 rather than silently choosing the newest one.
- CORS uses the explicit INREALM_CORS_ORIGINS allowlist and never enables credentialed browser requests. An empty allowlist disables cross-origin browser access by default.
- Owner-scoped binding update/disable and delete routes are available at PATCH and DELETE /api/v1/bindings/{binding_id}.
- Scene Pack v1 now accepts optional content.spatial, content.water, and content.weather settings while retaining the original panorama/model fields.

## Deployment limitations that remain

- require_owner still uses the local single-owner API key and returns local-owner. Do not expose this FastAPI owner API as a multi-tenant public service. Use the Go platform identity and owner-scoped APIs for production tenants.
- The in-memory rate limiter now periodically removes expired keys and caps its key cardinality, but it is still process-local. It is not a production multi-worker rate limiter; use a shared store or the Go platform limiter before scaling this service horizontally.
- Expired ticket/grant rows and unreferenced content-addressed files still need a scheduled retention/garbage-collection job.
- Local filesystem delivery remains the compatibility implementation. Object-store presigned delivery and the Viewer SHA-256 disk cache are separate, unimplemented steps.
- RegionBinding.enabled can be changed through the owner API, but it is not yet connected to Stripe or another billing provider. No payment webhook currently changes binding state automatically.
- The legacy browser preview shell and its ticket routes remain in the repository for compatibility; this work does not remove them or add new browser-side 3D features.
- Scene Pack spatial/environment values are creator-side fields. A publisher adapter must map them into the private Scene Origin Manifest v2 contract before the Go Scene Origin can consume them.
- CORS is not an authentication mechanism. Do not enable cookie credentials while wildcard origins are configured.

## Regression coverage

backend/tests/test_api_regressions.py exercises the API through FastAPI TestClient with an isolated in-memory SQLite database and temporary asset directory. It covers region scoping (including legacy whitespace and decimal-vector normalization), duplicate binding conflicts, single-use preview tickets, SHA-256 delivery headers, binding disable/delete, oversized upload rejection, and the explicit CORS allowlist.


## Scene Pack to Scene Origin compatibility

The new Scene Pack v1 spatial and shader fields are validated and stored by the FastAPI authoring API. They are not yet a direct Scene Origin v2 publish payload: Scene Pack supports multiple model GLBs plus an optional panorama, while the current private Origin manifest requires one scene_file. The publisher must bundle/convert those assets or the Origin contract must be extended before the Viewer can receive these settings from a published Scene Pack.
