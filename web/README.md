# InRealm2 Web Scene Viewer

A Vite + TypeScript + Three.js read-only viewer for Scene Pack v1 previews.

## Quick renderer smoke test

After starting the Vite app, open `http://localhost:5173/demo/cube` to load a self-contained blue glTF cube. Drag to orbit, right-drag to pan, and scroll to zoom. This route bypasses backend tickets and is only a rendering/asset-loader test.

The matching portable Scene Pack fixture is in `examples/cube-test/` on the Scene Pack workstream.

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


## Owner workspace (development)

Open `/manage` to connect with a development owner bearer token, create/list Scenes, upload a 2:1 panorama image, publish a Scene revision, duplicate a Scene with Save As, and bind a published Scene to an SL parcel.

The owner token is held in JavaScript memory only; it is not written to localStorage or cookies. This is a development workflow for the current token-map backend, not production account authentication. The management UI never displays storage paths or private delivery origins.

The visitor preview remains available at `/preview/{ticket}`, and `/demo/cube` remains the renderer smoke test.
