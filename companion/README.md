# InRealm Companion (P0)

Windows desktop proof of concept for the external 3D renderer.

## Requirements

- Windows 10/11
- Node.js 20.19+ or 22.12+ (LTS recommended)

## Run from source

```powershell
cd companion
npm install
npm start
```

The app opens an interactive desktop window and loads the bundled glTF cube. Drag to orbit, right-drag to pan, and use the wheel to zoom.

## Build a portable Windows executable

```powershell
npm install
npm run dist:win
```

The portable executable is written to `dist/`.

## Experimental overlay mode

```powershell
npm start -- -- --overlay
```

The transparent borderless overlay defaults to click-through, so mouse and keyboard interaction continue to reach the SL Viewer. It covers the primary display work area by default. You can manually align it to a Viewer client rectangle:

```powershell
npm start -- -- --overlay --x=100 --y=80 --width=1400 --height=900
```

Use `--interactive-overlay` only when you deliberately want the overlay to receive mouse input. Overlay mode is a positioning/composition experiment: it does not share the SL Viewer depth buffer, read its camera, hide neighboring parcel objects, or integrate into the Viewer render graph.

## Current limitations

P0 validates a separate real-time 3D renderer and glTF loading only. Viewer camera synchronization, panorama registration, depth-aware occlusion, parcel masking, and automatic Viewer detection are not implemented.
