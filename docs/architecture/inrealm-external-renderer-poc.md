# InRealm External Renderer POC

Status: architecture proposal; no executable renderer or Viewer hook is implemented yet.

## Goal

Display an InRealm panoramic Scene as genuine real-time 3D content in the same desktop composition as Second Life Viewer, without requiring a Viewer fork in the first milestone. The first product scope remains a view-only 360-degree environment; no locomotion, collision, physics, avatar transfer, or multiplayer simulation.

## Important distinction

A transparent always-on-top window can render a real 3D panorama, but it is still a separate desktop surface. It does not become part of the Viewer render graph. It cannot naturally participate in SL depth testing, object occlusion, selection, or per-object visibility.

A graphics API hook can potentially obtain the Viewer camera matrices and composite the external renderer into the Viewer frame. This is a compatibility-sensitive reverse-engineering task, not a guaranteed plugin interface. It must be validated against the exact Viewer build and graphics backend before committing to it.

## Proposed components

1. **InRealm Companion (Windows process)**
   - Loads a published, read-only Scene Pack manifest and glTF assets.
   - Renders a 360-degree panorama / sky environment and optional distant static geometry.
   - Provides a diagnostic mode with a visible cube, frame timing, camera pose, and connection state.
   - Keeps all scene assets and rendering independent from SL inventory and cache.

2. **SL Presence Gateway (existing LSL integration)**
   - Detects parcel/region presence and identifies the configured InRealm Scene binding through the backend.
   - May provide region/parcel identity and a scene session token to the companion through a local authenticated IPC rendezvous or backend polling.
   - Must not be treated as a camera sensor: LSL cannot read the Viewer camera transform, screen projection, depth buffer, or local render state.

3. **Viewer Camera Adapter (experimental)**
   - First investigate whether the target Viewer build exposes a supported local telemetry or debug interface.
   - If not, evaluate a read-only graphics hook for the actual OpenGL render path to capture view/projection matrices and viewport dimensions.
   - Do not patch SL movement, avatar state, or network protocol.
   - Keep the hook isolated behind a versioned adapter; fail closed when the Viewer build or graphics path is unknown.

4. **Compositor**
   - Initial fallback: borderless transparent overlay aligned to the Viewer client area. This proves 3D rendering and window alignment only; it does not prove in-world depth integration.
   - Advanced experiment: render the panorama using the captured Viewer camera orientation and composite during the Viewer frame. Depth-aware occlusion requires access to a compatible depth buffer or an explicit scene mask; neither is assumed available.
   - If reliable camera/depth access cannot be obtained without invasive modification, stop the hook path and reassess a small Viewer-side bridge rather than claiming the overlay is integrated.

## Milestones and acceptance criteria

### P0 — External 3D window proof

- A Windows companion launches independently of SL Viewer.
- It renders a self-contained blue glTF cube and a panoramic test environment.
- It can be positioned and resized over the Viewer client area.
- The cube rotates in the companion's own 3D camera.
- Acceptance: real 3D rendering works; this milestone does **not** claim camera synchronization or in-world integration.

### P1 — Viewer camera synchronization feasibility

- Identify the exact supported Viewer executable/build and graphics backend.
- Determine whether camera view/projection matrices can be obtained from a supported interface; otherwise create a throwaway read-only hook experiment.
- Compare captured camera yaw/pitch against deliberate Viewer camera movements.
- Acceptance: measured camera orientation tracks Viewer camera movement with stable latency and no Viewer crash over a repeatable test.

### P2 — Panorama alignment

- Render an equirectangular environment using the Viewer camera orientation and FOV.
- Validate yaw, pitch, roll, aspect ratio, viewport resize, UI scaling, and camera zoom.
- Acceptance: panorama remains visually registered while the user rotates and zooms the Viewer camera.

### P3 — Occlusion feasibility

- Determine whether depth buffer access is technically possible and stable for the supported Viewer build.
- Test whether SL geometry can correctly occlude InRealm geometry, and whether configured SL geometry can be excluded.
- Acceptance: publish a precise supported/unsupported matrix. Do not promise neighbor-object hiding until this test passes.

## Explicit constraints

- No silent process injection into third-party installations; the user explicitly launches and authorizes the companion.
- No credential collection, SL password handling, packet interception, or modification of SL network traffic.
- Do not scrape or upload SL cache/assets. Scene Pack assets are delivered by InRealm's own backend.
- Do not claim LSL can read camera pose or control Viewer rendering.
- Do not claim a topmost overlay is equivalent to a native Viewer scene.
- Preserve normal SL login, avatar rendering, movement, and interaction.

## Technical decision

Proceed with a staged external companion proof, but treat camera synchronization and depth integration as separate research gates. A plain transparent overlay is a fallback visualization only. The product requirement of a seamless, in-world 3D environment is met only if the camera registration and required occlusion tests pass.
