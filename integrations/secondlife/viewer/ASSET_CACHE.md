# Authenticated panorama asset cache adapter

This increment adds a transport-agnostic C++14 cache boundary for the native Viewer.

## Security contract

- Requires a configured HTTPS API origin with no arbitrary path/query/userinfo.
- Accepts only the exact same-origin relative endpoint `/api/v1/delivery/assets/{grant}`.
- Passes the current authenticated Viewer session bearer to the transport callback; the bearer is never stored in the cache descriptor or written to disk.
- Requires an opaque grant token, allowed image extension, SHA-256 digest and expiry within 300 seconds.
- Fetches bytes through an injected transport callback, verifies SHA-256 through an injected digest provider, writes to a private content-addressed cache, re-reads and verifies the temporary file, then atomically renames it.
- Produces the local path only after successful verification. No network, disk or digest work is performed by the sky render pass.

## Integration still required

The production Viewer adapter must supply:
1. A configured InRealm2 API origin.
2. The active opaque Viewer session bearer.
3. An LLHTTPClient-backed transport that sends the session bearer and scoped grant.
4. The Viewer SHA-256 implementation.
5. The Viewer-owned private cache root and lifecycle cancellation on parcel/region changes, exit and disconnect.

The standalone cache adapter is intentionally not coupled to LLAgent, Avatar state or HybridWorld. It does not itself resolve parcel identity or authorize a Scene; it consumes the descriptor/grant returned by the authenticated backend.
