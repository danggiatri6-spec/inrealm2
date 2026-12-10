# Go SL Gateway Implementation Notes

Branch: `integration/import-inrealm-platform-backend`

This document describes the first Go implementation slice. It does not declare production cutover readiness.

## Implemented routes

All management routes require the existing InRealm bearer/session authentication and derive the owner from the authenticated principal. Client-supplied owner IDs are not accepted.

| Method | Route | Behavior |
|---|---|---|
| POST | `/api/v1/gateways` | Create credential; raw token is returned only in this response |
| GET | `/api/v1/gateways` | List caller-owned credentials; never returns token |
| POST | `/api/v1/gateways/{gatewayID}/rotate` | Replace token and return the new token once |
| POST | `/api/v1/gateways/{gatewayID}/revoke` | Revoke credential |
| POST | `/api/v1/bindings` | Bind gateway to an active owned World and published Scene Package |
| GET | `/api/v1/bindings` | List caller-owned bindings |
| PATCH | `/api/v1/bindings/{bindingID}` | Enable or disable a binding |

Presence and preview routes use the Gateway bearer credential, not an InRealm user session:

| Method | Route | Behavior |
|---|---|---|
| POST | `/api/v1/sl/region-presence` | Authenticate gateway, rate-limit, resolve exact region binding, issue handoff URL |
| GET | `/api/v1/preview/{ticket}` | Atomically redeem a one-time ticket and issue a short-lived package download grant |

## SL request contract

The existing LSL request payload remains compatible:

```json
{
  "region_name": "Example Region",
  "region_corner": "<256, 512, 0>",
  "gateway_owner_id": "SL_PRIM_OWNER_UUID",
  "avatar_id": "SL_VISITOR_AVATAR_UUID"
}
```

Header: `X-InRealm-Gateway: <one-time-revealed-gateway-token>`.

The service normalizes region names (trim, collapse whitespace, lowercase) and region corners (remove whitespace), then requires an exact match on both fields for the authenticated gateway. It never chooses the newest binding as a fallback.

If `sl_owner_id` was configured when creating the Gateway, the incoming `gateway_owner_id` must match it. This is an additional consistency check only; it is not InRealm authentication.

Success response:

```json
{
  "avatar_id": "SL_VISITOR_AVATAR_UUID",
  "url": "https://<public-host>/preview/<opaque-ticket>"
}
```

The browser preview page is expected to call `GET /api/v1/preview/<opaque-ticket>` once. The ticket is stored only as a SHA-256 digest, expires after two minutes, and is consumed atomically. Concurrent or repeated redemption fails. Redemption rechecks Gateway revocation, the exact Gateway token generation used to issue the ticket, binding enablement, World ownership/lifecycle, package publication, and immutable package identity/hash. Rotating the Gateway credential invalidates all outstanding tickets issued under the previous token.

The bootstrap returns the external SL avatar UUID as a display/handoff reference, the package identity, and a five-minute Ed25519-signed `scene-package:read` download grant. The grant subject is the authenticated Gateway owner, not the SL avatar. It is restricted to the exact World, package, version, and manifest hash and is recorded in the existing revocable grant registry. It does not create an InRealm account or provide editing/membership privileges.

## Persistence and limits

- Gateway raw tokens and preview ticket values are never stored; only SHA-256 digests are stored.
- Gateway rate limiting uses one PostgreSQL row per Gateway (bounded key cardinality): 60 presence requests per rolling one-minute window.
- Region binding uniqueness is enforced by a partial unique index for enabled Gateway + region-corner pairs.
- Foreign keys bind region records to the Gateway owner and World owner, as well as the package's World; handoff tickets are constrained to the same Gateway, credential generation, owner, binding, World, and package.
- Audit records are written for handoff issuance and successful redemption.

## Required deployment configuration

- `DATABASE_URL` must point to PostgreSQL; the Go process applies embedded migrations at startup.
- `INREALM_PUBLIC_BASE_URL` must be the public HTTPS host serving the `/preview/<ticket>` browser page.
- `INREALM_SCENE_GRANT_SIGNING_KEY` must be configured with a valid base64 Ed25519 private key. Without it, presence can issue a ticket but preview redemption returns 503.
- Publish the corresponding Ed25519 public key to the private Scene delivery origin.
- Configure the LSL script's `API_URL` to `https://<public-host>/api/v1/sl/region-presence` and its one-time Gateway token.
- Reverse proxy must route `/api/v1/sl/region-presence` and `/api/v1/preview/*` to the Go service, and `/preview/*` to the browser preview shell. Enforce HTTPS.

## Not yet complete

This is an initial backend implementation slice. Before production cutover, still required:

1. PostgreSQL CI and integration test success on the final commit.
2. Management-operation audit coverage (create, rotate, revoke, bind, enable/disable).
3. A deployed browser preview shell that consumes the new Go bootstrap and requests the private Scene origin using the signed grant.
4. End-to-end LSL staging test, including multi-region gateways and rollback.
5. Operational metrics/alerting and an explicit rate-limit policy appropriate for region traffic.
6. Review of external SL prim ownership verification and ticket-link leakage controls (referrer policy, no third-party assets on the ticket page, no-store responses).

Keep Python FastAPI Gateway and preview routes available until all cutover gates pass.
