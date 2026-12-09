# InRealm2 (local runnable)

Scene authoring, immutable panorama delivery, parcel binding, and native Second Life Viewer integration.

A **Scene** is a read-only 360° equirectangular environment assigned to an SL parcel. The target experience is rendered inside the native SL Viewer; the standalone Three.js page is only a development/owner preview.

## What works locally

| Piece | Status |
|-------|--------|
| Scene Pack v1 (validate / import / export) | ✅ |
| Backend API (Scenes, revisions, assets, gateways, tickets) | ✅ |
| Web Scene Viewer (Three.js orbit/pan/zoom) | Development preview only |
| SL LSL region gateway (presence/URL handoff prototype) | Prototype |
| Content-addressed local asset storage | ✅ |
| Preview tickets + short-lived asset grants | ✅ |

## Quick start

```bash
cd inrealm2
chmod +x scripts/run_local.sh
./scripts/run_local.sh
```

In another terminal:

```bash
source .venv/bin/activate
export PYTHONPATH=$PWD
python scripts/seed_demo.py
```

Open the `preview_url` printed by the seed script in a browser.

- API docs: http://127.0.0.1:8000/docs  
- Health: http://127.0.0.1:8000/api/health  
- Owner API key: generated randomly by `scripts/run_local.sh` when not supplied. The script prints the generated local key once at startup. For persistent access, set `INREALM_OWNER_API_KEY` yourself before launch. Production requires a secret of at least 32 characters.  
  Send as `X-API-Key` or `Authorization: Bearer …`

## Owner API (summary)

```http
POST   /api/v1/scenes
GET    /api/v1/scenes
GET    /api/v1/scenes/{id}
PATCH  /api/v1/scenes/{id}
POST   /api/v1/scenes/{id}/duplicate
PUT    /api/v1/scenes/{id}/assets/{assetPath}
POST   /api/v1/scenes/{id}/revisions
POST   /api/v1/gateways          # returns one-time token
POST   /api/v1/gateways/{id}/revoke
POST   /api/v1/bindings
POST   /api/v1/sl/region-presence   # gateway auth via X-InRealm-Gateway
GET    /api/v1/preview/{ticket}
GET    /api/v1/delivery/assets/{grant}
GET    /preview/{ticket}            # HTML viewer shell
```

## Second Life

1. Create a gateway (`POST /api/v1/gateways`) and save the one-time token.
2. Bind it to a **published** Scene (`POST /api/v1/bindings`).
3. Edit `integrations/secondlife/lsl/inrealm2_region_gateway.lsl`:
   - replace the `YOUR-INREALM2-HOST` placeholder with your publicly reachable HTTPS backend host
   - set `GATEWAY_TOKEN`
4. Drop the script in a prim in the target region.

`llLoadURL` always shows a confirmation dialog; opening is never automatic.

## Project layout

```
backend/app/          FastAPI app, models, routers
web/viewer/           Three.js read-only preview
packages/scene_pack/  Safe Scene Pack v1 library
integrations/…/lsl/   Region gateway
scripts/              run_local.sh, seed_demo.py
docs/contracts/       Shared implementation contracts
data/                 SQLite DB + content-addressed blobs (local)
```

## Current security configuration\n\n- Configure browser origins with comma-separated `INREALM_CORS_ORIGINS`; wildcard origins are rejected.\n- Owner API authentication has no shared default key.\n- Uploads are size-limited while reading the request body.\n- Preview tickets are single-use and preview delivery checks that the Scene remains published.\n\n## Explicit non-goals (unchanged)

- No avatar entry, locomotion, physics, or multiplayer simulation
- No SL Viewer modification
- No SL inventory/asset transfer into InRealm

## Contracts

See `docs/contracts/shared-data-contract-v1.md` and `docs/contracts/scene-asset-panorama-delivery-v1.md`.
