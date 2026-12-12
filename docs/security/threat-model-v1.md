# InRealm2 v1 Threat Model

## Security boundary

V1 is a read-only Scene publishing and preview service. It is not an enterable world and does not execute user-authored code. The main trust boundaries are:

1. Scene creator's browser and uploaded Scene Pack.
2. InRealm2 API and persistent metadata/ticket database.
3. Per-region LSL gateway script running in Second Life.
4. Visitor browser opening a short-lived preview URL.
5. Scene asset storage/CDN (to be connected before end-to-end release).

## Assets and Scene Packs

**Threats**
- ZIP Slip/path traversal writes outside the extraction directory.
- ZIP bombs or oversized assets exhaust memory/disk/CPU.
- Duplicate archive entries or symlinks produce ambiguous extraction behavior.
- Malformed manifests or unsupported asset formats crash import/viewer code.
- glTF external URLs cause arbitrary network requests or make packs non-portable.
- Embedded executable content or scripts execute in the visitor context.

**Required controls**
- Enforce normalized relative POSIX paths; reject absolute paths, drive letters, backslashes, NUL, and parent traversal.
- Enforce archive file-count, per-file, total uncompressed-size, and compression-ratio limits.
- Reject symlinks and duplicate entries; validate the complete archive before writing files.
- Require a supported format/version and validate manifest and asset signatures.
- V1 glTF JSON resources are embedded as data URIs; external URLs and sidecar files are rejected. Prefer GLB.
- Never execute scripts, plugins, shaders supplied as executable code, or arbitrary runtime payloads from a pack.

## Owner accounts and gateway credentials

**Threats**
- Stolen owner bearer tokens allow Scene modification.
- Leaked LSL gateway token allows unauthorized region-presence requests.
- Gateway token reuse across regions expands compromise impact.
- A caller supplies a forged gateway owner UUID.

**Required controls**
- Owner management routes require authentication and enforce owner-scoped authorization.
- Gateway tokens are unique, high entropy, stored only as hashes, displayed once, and rotatable/revocable.
- One gateway credential maps to one configured SL object owner UUID and one region binding.
- Verify the request's gateway_owner_id against the configured SL owner UUID; do not confuse it with an InRealm account ID.
- Never request or store SL passwords. Never place shared platform secrets in LSL source.
- Keep object/script permissions restricted; assume authorized script viewers can read a live token.

## Preview tickets and visitor privacy

**Threats**
- A guessed or leaked ticket exposes a Scene.
- A ticket is replayed after expiry, gateway revocation, binding change, or Scene unpublishing.
- A visitor forwards a URL to another person.
- Referrer, browser cache, or logs leak ticket URLs.
- SL UUID is misrepresented as proof of browser identity.

**Required controls**
- Generate cryptographically random, short-lived tickets; store only ticket hashes.
- Scope tickets to a specific Scene revision, gateway, region name/corner, and visitor UUID at issuance.
- Re-check expiry, gateway revocation/rotation, current binding, and Scene publication/visibility at redemption.
- Use rate limits per gateway and visitor.
- Set Cache-Control: no-store and Referrer-Policy: no-referrer on preview responses.
- Do not log raw tickets or credentials.
- Treat the URL as a bearer capability: a standard browser request cannot prove the browser belongs to the recorded SL avatar. Do not claim cryptographic visitor authentication.
- Return only the read-only manifest/bootstrap and authorized assets; never expose storage credentials or editing endpoints.

## Web viewer and browser boundary

**Threats**
- Unsafe asset paths or remote URLs trigger arbitrary fetches.
- Untrusted content executes script.
- Cross-origin configuration exposes API responses.
- Preview page caches or leaks bearer tickets.

**Required controls**
- Resolve only normalized relative asset paths against a trusted asset base.
- Allow only configured HTTP/HTTPS asset origins and explicit CORS origins; do not use wildcard CORS with credentials.
- Use Three.js loaders only for supported static glTF; no eval, script execution, or user-provided runtime modules.
- Keep the UI read-only; no avatar, locomotion, physics, or multiplayer controls in v1.
- Do not cache preview bootstrap or expose tickets in referrer headers.

## Second Life platform boundary

LSL cannot silently force a browser to open, embed a 360 viewer, hide neighboring parcel objects, control the Viewer camera, or render glTF inside the Viewer. The gateway only detects region presence and calls llLoadURL, which requires visitor confirmation.

Do not describe these unavailable capabilities as implemented.

## Release blockers

- Asset upload/storage/delivery must enforce the same Scene Pack validation before exposing bytes.
- Production owner authentication and secret provisioning must replace the development token map.
- CI must pass on the exact PR head.
- SL gateway must be compiled and tested in a real SL simulator under expected occupancy.
- Preview-ticket expiry, scope, revocation, and rate-limit tests must pass.
- Browser asset hosting/CORS and no-store/no-referrer behavior must be verified in a deployed preview environment.
