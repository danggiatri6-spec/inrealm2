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

The app opens a desktop window and loads `assets/cube.gltf` with Three.js GLTFLoader. Drag to orbit, right-drag to pan, and use the wheel to zoom.

## Build a portable Windows executable

```powershell
npm install
npm run dist:win
```

The portable executable is written to `dist/`.

## Experimental overlay mode

```powershell
npm start -- --overlay
```

Overlay mode is a borderless always-on-top transparent desktop window. It is only a positioning/composition experiment. It does not share the SL Viewer depth buffer, read its camera, hide neighboring parcel objects, or integrate into the Viewer render graph.

## Current limitations

P0 validates a separate real-time 3D renderer and glTF loading only. Viewer camera synchronization, panorama registration, depth-aware occlusion, parcel masking, and automatic Viewer detection are not implemented.
