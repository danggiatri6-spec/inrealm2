# Backend API v1 Prototype

## Authentication

Owner-management routes require:

    Authorization: Bearer <owner-token>

For the current prototype, `INREALM_USER_TOKENS` is a JSON object mapping bearer tokens to internal owner IDs. This is a deployment seam only; it is not the final account/login system.

SL region presence uses a separate unique gateway credential:

    X-InRealm-Gateway: <gateway-token>

Only a SHA-256 digest is stored. The raw gateway token is returned once at creation or rotation.

## Scene lifecycle

- `POST /api/v1/scenes` — create a draft Scene.
- `GET /api/v1/scenes` — list the authenticated owner's Scenes.
- `GET /api/v1/scenes/{sceneId}` — read Scene and current manifest.
- `PATCH /api/v1/scenes/{sceneId}` — update title, description, visibility, or status.
- `POST /api/v1/scenes/{sceneId}/revisions` — append an immutable manifest revision.
- `POST /api/v1/scenes/{sceneId}/duplicate` — Save As; creates a new Scene ID and records sourceSceneId.

A Scene must have at least one revision before it can be published. Management operations are owner-scoped.

- `POST /api/v1/scenes/{sceneId}/revisions/{revision}/pack` — upload the complete `.inrealm` ZIP as `application/zip` (or `application/vnd.inrealm.scene-pack+zip`) after saving the matching manifest revision. Maximum request size is 256 MiB. The archive is validated with the canonical Scene Pack importer, and its manifest must exactly match the immutable revision. Assets are stored under the configured `INREALM_ASSET_ROOT` (default: `scene-assets` beside the database) and cannot be overwritten for that revision.

## Gateway provisioning and binding

- `POST /api/v1/sl/gateways` with `{"sl_owner_id":"<SL object owner UUID>"}` — create gateway and return a one-time token.
- `POST /api/v1/sl/gateways/{gatewayId}/rotate` — rotate the token; the old token stops authenticating immediately.
- `DELETE /api/v1/sl/gateways/{gatewayId}` — revoke the gateway.
- `PUT /api/v1/sl/gateways/{gatewayId}/binding` with `scene_id`, `region_name`, `region_corner`, and optional `enabled` — bind one published Scene to the gateway's region.

The gateway's configured SL owner UUID is distinct from the InRealm account owner ID. Presence requests must match the configured SL object owner.

## SL presence and preview

`POST /api/v1/sl/region-presence` accepts the documented fields and returns a five-minute preview URL. Requests are rate-limited per gateway and visitor. Only published public/unlisted Scenes can be handed off.

The returned visitor URL uses the web application route `/preview/{ticket}`. The web app calls `GET /api/v1/preview/{ticket}` to retrieve the read-only bootstrap containing the pinned Scene revision. It sets `Cache-Control: no-store` and `Referrer-Policy: no-referrer`. Tickets become invalid when expired, when the gateway is revoked, when the binding is disabled/changed, or when the Scene is no longer published/publicly previewable.

The preview bootstrap includes a ticket-scoped `assetBaseUrl`. The browser fetches referenced files through `GET /api/v1/preview/{ticket}/assets/{assetPath}`. The backend revalidates the preview ticket, current gateway/binding state, expiry, published visibility, pinned revision, and that the requested path is directly referenced by that revision's manifest. Unreferenced paths are not served. The ticket is a short-lived bearer credential for both the manifest and its referenced assets.

The ticket is a short-lived bearer URL. The backend records the visitor UUID that caused issuance, but a normal browser request cannot prove that the person opening the URL is that SL avatar. Anyone receiving the URL can use it until it expires. Do not describe this as cryptographic visitor authentication.

## Parcel panorama binding (new prototype endpoint)

The Viewer resolves its own current parcel identity; parcel identity is not supplied by the LSL gateway as authorization. Public/unlisted published Scenes can be resolved anonymously. Private Scenes require the matching owner bearer token.

- `PUT /api/v1/sl/parcels/panorama-binding` — owner-scoped create/update. Body: `scene_id`, `grid_id`, `region_id` (UUID), `region_handle` (integer), `parcel_id` (UUID), and optional `active`.
- `DELETE /api/v1/sl/parcels/panorama-bindings/{bindingId}` — delete an owner-scoped binding.
- `GET /api/v1/sl/parcels/panorama/resolve?grid_id=...&region_id=...&region_handle=...&parcel_id=...` — authenticated Viewer lookup using the exact four-part SL parcel identity.

A binding update increments its revision. Inactive bindings and mismatched parcel identities do not resolve. Private Scenes resolve only for their owner; public/unlisted published Scenes can be resolved by an authenticated user in this prototype.

The resolve response issues a two-minute, single-binding/single-revision asset grant only when the uploaded Scene Pack contains the referenced environment image. `assetDelivery.status=ready` includes `assetBaseUrl`, `panoramaAssetUri`, expiry and scope. The Viewer downloads only manifest-referenced files through `GET /api/v1/viewer/assets/{grant}/{assetPath}`. The backend rechecks expiry, published visibility, binding active state and binding revision on every request. Updating/disabling/deleting the binding invalidates an existing grant. If assets are missing, the response reports `assets_not_uploaded`; if the Scene has no environment image it reports `unsupported_scene`. This is a short-lived bearer grant, not cryptographic device authentication; use HTTPS and avoid logging the grant URL.

## Error envelope

All API errors use:

    {
      "error": {
        "code": "invalid_request",
        "message": "The request could not be processed",
        "requestId": "req_..."
      }
    }

## Prototype limitations

- SQLite supports local development and a single-process pilot only.
- Account login/registration and production token issuance are not included.
- Revision manifest validation is structural only until the Scene Pack validator is integrated.
- Preview bootstrap returns manifest data; asset delivery and the Web Scene Viewer are separate workstreams.
- No avatar runtime, locomotion, physics, multiplayer simulation, payment, or SL inventory transfer is implemented.
