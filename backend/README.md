# InRealm2 Backend API (v1 prototype)

## Scope

This service implements the initial API surface for Scene metadata/revisions, Save As, per-gateway credentials, region-to-Scene bindings, SL region-presence handoff, and read-only preview-ticket lookup.

It is a prototype foundation, not a production deployment. Scene Pack archive validation is implemented in the separate Scene Pack workstream and must be integrated before accepting uploaded packs or treating arbitrary revision manifests as trusted.

## Run locally

Python 3.11+:

    python -m venv .venv
    . .venv/bin/activate
    pip install -r backend/requirements.txt

Set an owner bearer-token mapping (JSON object of API token to internal user ID):

    export INREALM_USER_TOKENS='{"replace-with-long-random-token":"local-owner-1"}'
    export INREALM_DATABASE='./var/inrealm.sqlite3'
    export INREALM_PUBLIC_BASE_URL='https://preview.example.com'
    export INREALM_CORS_ORIGINS='https://preview.example.com,http://localhost:5173'

Start:

    uvicorn backend.app:app --host 127.0.0.1 --port 8000

Health check: GET /health

## Authentication

- Scene and gateway-management routes require Authorization: Bearer <token>.
- Public/unlisted published parcel panorama resolution is anonymous so an SL visitor's Viewer can fetch the bound Scene; private parcel Scenes require the matching owner's bearer token. Supplying an invalid bearer token is rejected.
- Configure INREALM_CORS_ORIGINS with the exact trusted web application origins; wildcard origins are not enabled.
- For this prototype, bearer-token-to-user mappings are supplied by the INREALM_USER_TOKENS environment variable. This is a deployment integration seam, not a user login system.
- Gateway requests use the unique X-InRealm-Gateway credential. Only its SHA-256 digest is stored.
- Gateway creation and rotation return the raw credential once. Store it securely and restrict LSL object/script permissions.
- Gateway creation requires the SL owner UUID. The LSL request's gateway_owner_id is checked against this configured SL owner, not the InRealm account ID.

## Initial workflow

1. Create a Scene (draft).
2. Save a v1 manifest revision.
3. Publish the Scene with PATCH /api/v1/scenes/{sceneId}.
4. Create a gateway with its SL object owner UUID.
5. Bind the gateway to the published Scene and exact region name/corner.
6. Configure the returned gateway token in the LSL script.
7. POST /api/v1/sl/region-presence returns a short-lived preview URL.
8. The visitor opens the web app route /preview/{ticket}; the web app fetches GET /api/v1/preview/{ticket} for the read-only bootstrap payload.

## Known prototype limits

- SQLite is intended for local development and a single-process pilot, not horizontally scaled production.
- Owner authentication is an environment-configured token map; no account registration, password login, or OAuth flow is included.
- Revision creation reuses the canonical Scene Pack v1 manifest/path validator. Binary image/glTF validation is performed by Scene Pack import/export when the asset bytes are available; the API does not yet accept or deliver uploaded asset files.
- Preview bootstrap returns the manifest but does not yet serve the referenced asset files; connect it to the Scene Pack/object-storage layer and Web Scene Viewer before end-to-end launch.
- Tickets are short-lived bearer URLs. A recipient can forward a URL until it expires; the visitor UUID is recorded at issuance but cannot be cryptographically proven by an ordinary browser request.
- No payment, entitlement, avatar runtime, locomotion, physics, or multiplayer simulation is included.
