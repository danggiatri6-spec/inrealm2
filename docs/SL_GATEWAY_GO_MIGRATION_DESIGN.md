# SL Gateway → Go Platform Migration Design

Status: proposed implementation design; not an implementation or production-readiness claim.

Target branch: `integration/import-inrealm-platform-backend`

## 1. Decision

Implement the SL Region Gateway as a compatibility adapter in the Go platform. Keep the existing LSL request shape and response shape during the transition, but correct region resolution and ticket semantics.

The Gateway is an external integration credential. It is not an InRealm user, an SL avatar identity provider, or a Viewer login mechanism.

The Go platform remains authoritative for:
- InRealm user identity and authenticated owner operations;
- World ownership and membership authorization;
- Scene Package publication, status, access policy, and revision identity;
- gateway credential lifecycle, region bindings, handoff capabilities, revocation, and audit events.

Do not shut down the Python FastAPI gateway until the Go adapter passes the compatibility and end-to-end gates in this document.

## 2. Findings in the Python prototype that must not be copied

Source review of `backend/app/routers/sl.py`, `gateways.py`, `models.py`, `schemas.py`, `security.py`, `services/rate_limit.py`, and the LSL script found:

1. **Region mapping is not actually resolved by region.** The request sends `region_name` and `region_corner`, but the handler selects the newest enabled binding for the gateway and ignores both fields. A gateway configured for multiple regions can route visitors to the wrong Scene.
2. **`gateway_owner_id` is accepted but ignored.** It is descriptive LSL metadata only in the current handler; it must not be treated as authentication. The token is the credential.
3. **Preview ticket redemption is replayable.** The handler sets `redeemed = True` after bootstrap but does not reject a previously redeemed ticket. Single-use behavior is not enforced.
4. **Rate limiting is process-local and unbounded by key cardinality.** The in-memory dictionary is not suitable for a multi-instance production service and needs bounded/shared storage.
5. **Development defaults are unsafe for public deployment.** The Python owner key has a development default and the public base URL defaults to HTTP localhost. The Go production adapter must not inherit either behavior.
6. **Python owner identity is a local constant (`local-owner`).** It cannot be copied into Go, where owner operations must be authorized against authenticated InRealm UUIDs and World membership/ownership.

## 3. Resource model and ownership boundary

Use a normalized Go/PostgreSQL model. Exact SQL names may follow existing migration conventions, but preserve these relationships:

### Gateway credential
- `id`: UUID or opaque stable identifier.
- `owner_user_id`: FK to InRealm `users.id`.
- `token_hash`: unique hash; raw token returned once at creation/rotation only.
- `label`, `revoked_at`, `created_at`, `rotated_at`.
- Never store or return the raw token after creation.
- Revoke and rotate must invalidate the previous token immediately.

### Region binding
- `id`: UUID.
- `gateway_id`: FK to gateway credential.
- `world_id`: FK to `worlds.id`.
- `scene_package_id`: FK to `world_scene_packages.id` (or a stable package-version reference).
- `region_name`: normalized descriptive region name.
- `region_corner`: canonical representation of the SL region corner.
- `enabled`, `created_at`, `updated_at`.
- Add a unique active mapping constraint for the same gateway + canonical region identity. Do not rely on insertion order or “latest row wins”.
- Binding creation must verify the caller owns/administers the World and has permission to bind the selected published Scene Package.

The current Python `RegionBinding.scene_id` cannot map directly to the Go package catalog. Go's Scene Package is scoped to a World and has an immutable version identity; the binding must reference that published package/version, not a free-floating Python Scene ID.

### Handoff capability
- Store only a hash of a cryptographically random opaque ticket.
- Bind the ticket to gateway, binding, World, Scene Package/version, external SL avatar UUID, issue time, expiry, and redemption state.
- Treat avatar UUID as an external visitor reference only. It is not an InRealm principal and must not grant account access.
- Enforce single-use redemption atomically (conditional update/transaction). A second redemption must fail.
- Ticket scope is read-only preview. It must not grant world entry, editing, membership, asset upload, or Viewer login.
- Asset grants issued from the bootstrap must be separately scoped, short-lived, and limited to the immutable package version.

### Audit and rate limiting
- Record gateway creation, rotation, revocation, binding changes, handoff issuance, failed auth, throttling, and redemption.
- Apply shared rate limits across Go instances, at minimum by gateway + avatar and also by gateway/IP where available. Bound key cardinality and retention.
- Revocation must be checked on every presence request; existing tickets should have an explicit revocation policy (recommended: reject if gateway or binding was revoked before redemption).

## 4. HTTP compatibility contract

Keep these routes initially:

| Method | Route | Purpose |
|---|---|---|
| POST | `/api/v1/gateways` | Create gateway; reveal token once |
| GET | `/api/v1/gateways` | List caller's gateways; never reveal tokens |
| POST | `/api/v1/gateways/{id}/revoke` | Revoke credential |
| POST | `/api/v1/gateways/{id}/rotate` | Rotate credential; reveal new token once |
| POST | `/api/v1/bindings` | Bind a gateway + SL region to a published World Scene Package |
| GET | `/api/v1/bindings` | List caller-authorized bindings |
| PATCH | `/api/v1/bindings/{id}` | Enable/disable or update binding |
| POST | `/api/v1/sl/region-presence` | LSL-authenticated region handoff |
| GET | `/api/v1/preview/{ticket}` | Redeem ticket once and return read-only preview bootstrap |

Presence request compatibility:

```json
{
  "region_name": "Example Region",
  "region_corner": "<x, y, z>",
  "gateway_owner_id": "SL_PRIM_OWNER_UUID",
  "avatar_id": "SL_VISITOR_AVATAR_UUID"
}
```

Header: `X-InRealm-Gateway: <gateway-token>`.

The backend must resolve the binding by the authenticated gateway and canonical region identity. `gateway_owner_id` may be checked against the configured external SL prim owner if an explicit binding field is added, but it is never proof of an InRealm account or authorization. If region name/corner is ambiguous or no exact binding exists, fail closed with 404/409; never fall back to the newest binding.

Keep the existing browser bootstrap contract during migration: the LSL URL remains `/preview/<opaque-ticket>` (the browser shell), and that shell fetches `GET /api/v1/preview/<opaque-ticket>` exactly once to obtain the read-only bootstrap. Do not introduce a second competing handoff redemption route.\n\nKeep the current LSL-compatible success shape during migration:

```json
{
  "avatar_id": "SL_VISITOR_AVATAR_UUID",
  "url": "https://<configured-public-host>/preview/<opaque-ticket>"
}
```

The public URL must be HTTPS in production and point only to a read-only preview. The LSL `llLoadURL` prompt is user-mediated; the service must not assume the user opened the URL.

## 5. Go route and service boundaries

Register a dedicated `slgateway` package/handler in `cmd/inrealm/main.go`, rather than putting the integration into the Viewer device-authorization package.

Suggested interfaces:
- `GatewayCredentialStore`: create/list/rotate/revoke/resolve token.
- `RegionBindingStore`: create/list/update/resolve exact region binding with World authorization.
- `HandoffStore`: issue and atomically redeem scoped handoff capabilities.
- `PresenceRateLimiter`: shared, bounded rate-limit decision.
- `HandoffURLBuilder`: build URL from an explicitly configured HTTPS public base URL.

Use the existing `identity.Authenticator` for owner-management routes. Use the dedicated Gateway token resolver only for the LSL presence route. Do not accept a user-supplied owner ID as an authorization substitute.

The existing Go Viewer device authorization endpoints are unrelated and must remain separate.

## 6. Migration and compatibility sequence

1. Add PostgreSQL migrations for gateway credentials, region bindings, handoff capabilities, and audit events. Add foreign keys to `users`, `worlds`, and the published Scene Package/version identity.
2. Implement repository/store methods with transactional ownership checks and exact region resolution.
3. Implement management routes with authenticated InRealm owner authorization.
4. Implement the LSL presence route with hashed token lookup, revocation check, exact region binding, shared rate limiting, and short-lived ticket issuance.
5. Implement atomic one-time ticket redemption and package-version-scoped preview bootstrap.
6. Add contract tests using the exact LSL payload and response shape, including multi-region routing and invalid/revoked credentials.
7. Add PostgreSQL integration tests for concurrent ticket redemption (exactly one success), concurrent migration, binding uniqueness, owner isolation, and revocation.
8. Run a staging LSL test against the Go endpoint while Python remains available as rollback.
9. Update the LSL script's API URL/configuration only after staging passes. Keep the old endpoint available during the rollback window.
10. Retire Python gateway/preview routes only after traffic is switched and operational evidence confirms no dependency remains.

## 7. Required acceptance tests

- A gateway bound to two distinct regions routes each region to its own Scene Package.
- Unknown region, disabled binding, unpublished package, archived/suspended World, and mismatched external owner (if configured) fail closed.
- Gateway A cannot list, modify, revoke, or bind Gateway B.
- A non-owner/non-authorized World member cannot bind a package.
- Token is shown once; database contains only its hash; rotation invalidates the old token; revocation blocks new presence requests.
- SL avatar UUID never creates or resolves an InRealm user.
- Presence response is HTTPS and contains no storage URL, raw credential, or private manifest.
- Ticket expires; first redemption succeeds; concurrent/repeated redemption fails.
- Ticket cannot be reused for another avatar, gateway, region, package, or revision.
- Revoking the gateway/binding before redemption follows the documented invalidation policy.
- Rate limiting is shared across service instances and does not grow without bound.
- Existing Viewer device authorization continues to work independently.

## 8. Current cutover status

Not ready to cut over. This document is a design baseline only. The Go implementation, schema migrations, LSL contract tests, staging test, and rollback evidence are still required. Keep PR #37 open and draft; do not merge as part of this work.
