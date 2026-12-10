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

## Gateway provisioning and binding

- `POST /api/v1/sl/gateways` with `{"sl_owner_id":"<SL object owner UUID>"}` — create gateway and return a one-time token.
- `POST /api/v1/sl/gateways/{gatewayId}/rotate` — rotate the token; the old token stops authenticating immediately.
- `DELETE /api/v1/sl/gateways/{gatewayId}` — revoke the gateway.
- `PUT /api/v1/sl/gateways/{gatewayId}/binding` with `scene_id`, `region_name`, `region_corner`, and optional `enabled` — bind one published Scene to the gateway's region.

The gateway's configured SL owner UUID is distinct from the InRealm account owner ID. Presence requests must match the configured SL object owner.

## SL presence and preview

`POST /api/v1/sl/region-presence` accepts the documented fields and returns a five-minute preview URL. Requests are rate-limited per gateway and visitor. Only published public/unlisted Scenes can be handed off.

The returned visitor URL uses the web application route `/preview/{ticket}`. The web app calls `GET /api/v1/preview/{ticket}` to retrieve the read-only bootstrap containing the pinned Scene revision. It sets `Cache-Control: no-store` and `Referrer-Policy: no-referrer`. Tickets become invalid when expired, when the gateway is revoked, when the binding is disabled/changed, or when the Scene is no longer published/publicly previewable.

The ticket is a short-lived bearer URL. The backend records the visitor UUID that caused issuance, but a normal browser request cannot prove that the person opening the URL is that SL avatar. Anyone receiving the URL can use it until it expires. Do not describe this as cryptographic visitor authentication.

## Parcel panorama binding (new prototype endpoint)

The authenticated Viewer resolves its own current parcel identity; it does not accept a parcel identity supplied by the LSL gateway as authorization.

- `PUT /api/v1/sl/parcels/panorama-binding` — owner-scoped create/update. Body: `scene_id`, `grid_id`, `region_id` (UUID), `region_handle` (integer), `parcel_id` (UUID), and optional `active`.
- `DELETE /api/v1/sl/parcels/panorama-bindings/{bindingId}` — delete an owner-scoped binding.
- `GET /api/v1/sl/parcels/panorama/resolve?grid_id=...&region_id=...&region_handle=...&parcel_id=...` — authenticated Viewer lookup using the exact four-part SL parcel identity.

A binding update increments its revision. Inactive bindings and mismatched parcel identities do not resolve. Private Scenes resolve only for their owner; public/unlisted published Scenes can be resolved by an authenticated user in this prototype.

**Important limitation:** the current resolve response is metadata-only and explicitly reports `assetDelivery.status=not_configured`. It does not issue a scoped asset grant, return an asset origin URL, or prove that panorama bytes can be fetched. Immutable package delivery, grant expiry/revocation, and asset digest verification remain required before Viewer activation.

## Immutable Scene assets and panorama delivery

- `PUT /api/v1/scenes/{sceneId}/assets/{assetPath}` — owner-only raw-byte upload. Initial maximum is 64 MiB. Only normalized Scene Pack paths and allowlisted image/glTF extensions are accepted. The response includes SHA-256, byte size and media type; private storage paths are never returned.
- `POST /api/v1/scenes/{sceneId}/revisions` — validates the Scene Pack manifest, rejects missing referenced assets, and snapshots each referenced asset digest into the immutable revision.
- `GET /api/v1/sl/parcels/panorama/resolve` — when the active published revision has an uploaded equirectangular environment, returns a five-minute opaque grant bound to the authenticated user, exact asset digest/revision, and current parcel binding revision.
- `GET /api/v1/delivery/assets/{grant}` — requires the same authenticated user and a still-active matching parcel binding revision. It verifies the stored SHA-256 before serving bytes, with private no-store headers.

The development adapter stores bytes in a private local content-addressed directory configured by `INREALM_ASSET_ROOT` (defaults beside the SQLite database). It is not a production object-store deployment. Grants are opaque, stored hashed, read-only and expire after five minutes. No publisher URL fetch proxy or public asset origin is provided.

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
