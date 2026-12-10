# Native Viewer Region Scene Bootstrap

Status: first Go API implementation slice. The endpoint is authenticated with the existing InRealm session/device identity and does not use the SL Gateway bearer token.

## Request

```http
GET /api/v1/viewer/region-scene?region_name=Example%20Region&region_corner=%3C256%2C512%2C0%3E
Authorization: Bearer <InRealm Viewer session>
```

Both region fields are required. The server applies the same canonicalization as SL Gateway bindings: region name is trimmed, whitespace-collapsed and lowercased; region corner whitespace is removed. Matching requires both normalized values exactly.

## Response behavior

- `200 OK`: one unambiguous enabled binding exists, its Gateway/owner/World/Scene Package remain active, and the authenticated Viewer user has current package access.
- `204 No Content`: no matching binding, disabled/revoked Gateway, inactive World, unpublished package, or no current entitlement. The response is deliberately indistinguishable for these cases so the endpoint does not disclose private binding existence.
- `400 Bad Request`: either region field is absent or invalid.
- `401 Unauthorized`: no valid InRealm Viewer identity.
- `409 Conflict`: multiple different active Scene Packages claim the same exact region. The API never picks an arbitrary Gateway or newest binding.
- `503 Service Unavailable`: signing key, grant registry, or trusted HTTPS origin configuration is unavailable.

A successful response contains immutable package identity, the manifest endpoint descriptor and a five-minute-or-shorter Ed25519 grant. The grant subject is the authenticated InRealm Viewer user. The Viewer sends this grant only to the configured Scene Origin, never its InRealm session token.

```json
{
  "scene": {
    "world_id": "…",
    "package_id": "…",
    "scene_id": "ocean",
    "version": "1.0.0",
    "manifest": {
      "url": "https://scene-origin.example/v1/worlds/…/packages/…/1.0.0/manifest",
      "sha256": "<64 lowercase hex>",
      "schema_version": 1
    }
  },
  "download_grant": {
    "token": "<short-lived bearer>",
    "token_type": "Bearer",
    "audience": "inrealm-scene-origin",
    "scope": "scene-package:read",
    "expires_at": "…"
  }
}
```

The manifest is fetched from the private Scene Origin using the grant. This is intentional: the platform catalog stores the immutable manifest digest, not the manifest document or publisher-controlled URL. The origin verifies the manifest digest and package/version claims before returning bytes.

## Deployment

Set `INREALM_SCENE_ORIGIN_BASE_URL` on the Go API to the trusted public HTTPS base URL of the private Scene Origin. Do not derive it from `world_scene_packages.manifest_url`. The matching Ed25519 public key must be configured on the origin.

## Spatial manifest v2 migration boundary

The current private Scene Origin accepts its own `schema_version: 1` manifest. It is not the Python `inrealm-scene-pack` ZIP manifest v1. These formats must not be treated as interchangeable.

The next compatible manifest revision is `schema_version: 2` for the private origin contract. It will add a required `spatial` object with:
- `coordinate_system`: explicit source coordinate convention (`sl_region_z_up` or `gltf_y_up`);
- `region_size_m`: two positive finite values, normally [256, 256];
- `region_offset_m`: three finite values in metres;
- `rotation_degrees`: finite yaw about the SL region Z axis;
- `water_height_m`: finite SL-world Z height, with 20.0 only as an explicit default chosen by the publisher, not a server assumption.

It will also add optional `environment` shader inputs with bounded finite values: water wave amplitude/speed, wetness in [0,1], and fog RGB in [0,1]. Units and coordinate transforms are part of the versioned schema; clients must reject unknown schema versions and must not guess axis conversion.

The origin must validate the v2 fields and include the exact manifest bytes in its SHA-256. The InRealm API remains manifest-agnostic: it signs the digest and returns the origin route. This preserves a clean boundary between authorization/catalog and immutable content delivery.
