# Owner Console Developer Guide

Status: documents the current local helper page in `web/owner/index.html`. It is a development console, not a production account-management application.

## 1. Scope

The page currently provides a small set of direct Cloud API operations:
- configure a Cloud API base URL and enter an owner API key;
- list Scenes and create a private draft Scene;
- set a Scene's `draft` or `published` status;
- create a gateway and display its one-time token;
- bind a gateway to the selected Scene;
- simulate an SL region-presence request using the gateway token and open the returned preview URL.

It does not provide full Scene editing, asset upload, manifest authoring, revision history, credential provisioning/revocation, gateway rotation, binding management, audit history, or production-grade account/session management.

## 2. Implementation structure

The page is a single HTML document with inline CSS and JavaScript:
- `#base`: API origin input; trailing slash is removed before requests.
- `#key`: owner API key input.
- `#sceneId`, `#status`: Scene selection and publication state.
- `#gatewayId`, `#gatewayToken`: gateway identity and one-time token returned by creation.
- `#out`: JSON/text result display.
- `headers()`: constructs `X-API-Key` and optional JSON content type.
- `listScenes()`, `createScene()`, `setStatus()`, `createGateway()`, `bindGateway()`, `simulatePresence()`: direct fetch wrappers around the Cloud API.

There is no frontend framework, package manager, bundler, router, shared API client, persistent browser storage, or automated UI test harness in this page today.

## 3. API calls made by the page

| UI action | Request | Credential |
|---|---|---|
| List Scenes | `GET /api/v1/scenes` | `X-API-Key` |
| Create Scene | `POST /api/v1/scenes` | `X-API-Key` |
| Update status | `PATCH /api/v1/scenes/{id}` | `X-API-Key` |
| Create gateway | `POST /api/v1/gateways` | `X-API-Key` |
| Bind gateway | `POST /api/v1/bindings` | `X-API-Key` |
| Simulate presence | `POST /api/v1/sl/region-presence` | `X-InRealm-Gateway` |

The exact request/response schemas are owned by the Cloud backend. Do not infer authorization from UI state; every operation must be authorized by Cloud.

## 4. Credential handling

The page's helper text says the owner key is held only in the page session. The current code does not write it to localStorage or sessionStorage. Do not add persistent storage, analytics, telemetry, URL query parameters or console logging for credentials.

Gateway creation returns the raw gateway token once. The page displays it so a developer can copy it into a test LSL script. Treat it as a secret:
- never commit it;
- never paste it into a public issue or screenshot;
- do not reuse it across unrelated test environments;
- revoke it after testing when the environment supports that operation.

This page is served as static JavaScript and is not a secure production credential vault. Use only in a trusted development environment over a trusted connection. Do not embed privileged provisioning keys here.

## 5. Current limitations and known behavior

- The default API base and owner key are local-development defaults, not production configuration.
- The page does not validate that the entered API base is a trusted HTTPS origin.
- The page has no consistent error envelope handling, loading state, timeout, retry policy, or disabled-button state.
- Some actions assume JSON responses; network errors and non-JSON failures are not presented consistently.
- The page does not validate Scene ownership or gateway/Scene association locally; Cloud must enforce both.
- The simulated presence payload uses fixed local test values. It is not an identity assertion for a real SL resident.
- The page calls `window.open` on a successful response; browser popup policy may block it depending on user interaction timing.
- It does not expose owner credential provisioning/revocation or gateway revocation, even though Cloud has dedicated endpoints.

## 6. Extension guidance

Before turning this helper into a production owner application:
1. define an explicit login/session and credential lifecycle; never ship a shared default key;
2. move API access into a small tested client module with a single configured HTTPS origin;
3. add typed request/response schemas generated or checked against Cloud OpenAPI;
4. handle non-2xx responses, timeouts, cancellation and retryable errors consistently;
5. add Scene revision, asset upload and validation workflows without exposing storage internals;
6. add gateway revoke/rotate and binding inspection flows;
7. add accessibility, responsive UI, confirmation for destructive/publication actions and automated browser tests;
8. document and test CSRF/CORS/authentication decisions before using cookies or credentialed cross-origin requests.

Keep the Owner Console separate from the public visitor Viewer. Owner credentials must never be passed to the Viewer or embedded in preview links.
