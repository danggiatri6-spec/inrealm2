# InRealm2 Web Scene Viewer

A Vite + TypeScript + Three.js read-only viewer for Scene Pack v1 previews.

## Run

    cd web
    npm install
    npm run dev

Configure:

- `VITE_API_BASE_URL`: backend API origin. Defaults to the current origin.
- `VITE_SCENE_ASSET_BASE_URL`: optional base URL for Scene assets. A preview bootstrap may instead provide `assetBaseUrl`.

The visitor page route is `/preview/{ticket}`. It calls `GET /api/v1/preview/{ticket}` with cache disabled and no credentials.

## Supported v1 rendering

- Equirectangular environment image mapped onto an inward-facing sphere.
- Static glTF 2.0 GLB/JSON models.
- Orbit, pan, and zoom via OrbitControls.
- Read-only preview; no avatar, locomotion, collision, physics, multiplayer, script execution, or editor controls.

## Current integration boundary

The current backend prototype returns the manifest bootstrap but does not yet deliver Scene asset bytes or an `assetBaseUrl`. The viewer therefore shows an explicit asset-hosting warning until backend/object-storage asset delivery is connected. The viewer does not guess asset URLs or fetch arbitrary external paths.
