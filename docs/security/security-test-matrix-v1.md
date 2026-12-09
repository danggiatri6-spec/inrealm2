# InRealm2 v1 Security Acceptance Matrix

This matrix is the release checklist for the Scene Pack, Backend API, SL Gateway, and Web Scene Viewer workstreams.

| Area | Test | Expected result | Severity |
|---|---|---|---|
| Scene Pack | `../`, absolute, drive-letter, backslash, URL, NUL paths | Reject before extraction | Critical |
| Scene Pack | Duplicate ZIP entries and symlink entries | Reject | High |
| Scene Pack | Per-file/total size, file-count, compression-ratio limit | Reject before writing files | Critical |
| Scene Pack | Missing referenced asset or unsupported format version | Reject | High |
| Scene Pack | External glTF URL/sidecar URI | Reject in v1 | High |
| Scene Pack | Invalid GLB header/version/declared length | Reject | High |
| Scene Pack | Valid pack round-trip | Preserve manifest and assets | High |
| Scene Pack | Save As | New Scene ID; sourceSceneId retained | High |
| API | Missing/invalid owner bearer token | 401 with common error envelope | Critical |
| API | Owner A reads/updates Owner B Scene | 404/403; no data leakage | Critical |
| API | Publish Scene without a revision | 409 | High |
| API | Raw gateway token stored in DB | Must never occur; only hash is stored | Critical |
| API | Invalid/revoked/rotated gateway credential | 401 | Critical |
| API | Forged gateway_owner_id | 403 | Critical |
| API | Region name/corner does not match binding | 404 | High |
| API | Private or unpublished Scene handoff | 404 | Critical |
| API | Visitor/gateway request exceeds rate limit | 429 | High |
| Preview | Random/unknown/expired ticket | 404 | Critical |
| Preview | Ticket reused after gateway revocation/rotation | 404 | Critical |
| Preview | Ticket reused after binding change/disable | 404 | Critical |
| Preview | Ticket used after Scene is unpublished/private | 404 | Critical |
| Preview | Ticket URL appears in cache/referrer headers | Must not occur | High |
| Preview | Ticket is forwarded to another browser | Document as bearer-link limitation; do not claim visitor identity proof | High |
| Viewer | Absolute, URL, encoded traversal, or parent path | Reject | Critical |
| Viewer | Script/runtime content in Scene Pack | Never execute | Critical |
| Viewer | Invalid/expired preview | Show safe error, no private details | Medium |
| SL Gateway | First visitor arrival | One request and at most one prompt per visit | High |
| SL Gateway | 5xx/429/malformed response | No URL prompt; retry only after cooldown | High |
| SL Gateway | Response avatar differs from request | Reject | Critical |
| SL Gateway | Non-HTTPS URL | Reject | Critical |
| SL Gateway | Visitor leaves before response | No prompt to departed visitor | Medium |
| SL Gateway | Gateway token exposed | Rotation/revocation immediately invalidates it | Critical |

## Required evidence before production

- Successful CI run on the exact merge candidate for all relevant workstreams.
- Unit and integration test logs for Scene Pack and API.
- Manual LSL compile/runtime test in a real SL region.
- Browser smoke test for preview page, asset fetch, CORS, expired ticket, and cache headers.
- Security review of asset storage and deployment configuration.
- Documented credential rotation/revocation procedure.
