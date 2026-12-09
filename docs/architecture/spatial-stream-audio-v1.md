# Spatial Stream Audio v1

Status: proposed feature contract; documentation only. This document does not claim that playback, UI, API or Viewer integration is implemented.

## Goal

Allow a tenant to configure an independent audio stream for a bounded three-dimensional space. Each stream has exactly one anchor point. Its playback region is a cube centered on that anchor.

The same rule applies to SL parcel ground space and to Skyboxes at any altitude. Each ground area or Skybox may have its own stream configuration. Multiple floors are distinguished by their Z coordinates, even when their X/Y footprints overlap.

## Configuration model

A stream configuration contains:

- `stream_id`: stable identifier within the owning tenant/Scene scope.
- `url`: tenant-configured audio stream URL.
- `anchor`: one 3D point (`x`, `y`, `z`) in the canonical SL region-local coordinate space.
- `cube_size`: length of each cube edge, in meters; the same size applies to X, Y and Z.
- `enabled`: whether this stream is active.
- `volume`: tenant-configured playback volume.

The cube is centered on the anchor. If its edge length is `S`, a listener is inside when all three conditions hold:

```text
abs(listener.x - anchor.x) <= S / 2
abs(listener.y - anchor.y) <= S / 2
abs(listener.z - anchor.z) <= S / 2
```

Boundary points are included. No separate radius, per-axis dimensions, polygon, cylinder or additional zone shape is part of v1.

Example:

```json
{
  "stream_id": "stream_001",
  "url": "https://example.com/live.mp3",
  "anchor": { "x": 100, "y": 100, "z": 250 },
  "cube_size": 40,
  "enabled": true,
  "volume": 0.7
}
```

This example defines a 40m × 40m × 40m cube centered at (100, 100, 250).

## Listener position and Second Life authority

- The listener position is read from the real SL Avatar/Agent position maintained by the SL Viewer.
- Use the same canonical SL region-local coordinate space for the listener and stream anchor, including the Z/altitude coordinate.
- Do not use a separate InRealm Avatar, HybridWorld locomotion controller, simulated transform or replicated Avatar position. InRealm2 must not take authority over Avatar movement or physics.
- The audio feature must not intercept, suppress, synthesize or rewrite SL input/movement packets or simulator updates.
- The anchor is an audio configuration point only; it does not move, attach to, or otherwise modify the SL Avatar.

## Playback behavior

- When enabled and the listener is inside the cube, the Viewer may play that stream.
- When the listener leaves the cube, playback must stop or fade out according to the product playback transition setting. The exact default transition duration is a UI/product decision and is not fixed by this contract.
- Each stream is independently configured. Ground-level SL space and each Skybox can therefore use separate anchors and streams.
- The feature is spatial eligibility based on the cube test; it does not imply acoustic occlusion, room reverberation, directional audio or distance attenuation inside the cube.
- Behavior when multiple enabled stream cubes contain the listener simultaneously (priority, mixing or selection) remains an explicit product decision and must not be guessed by an implementation.

## Ownership and security

- Stream configuration is tenant-owned and must be checked against the tenant's existing authorization boundary.
- Treat stream URLs as untrusted input. Validate allowed schemes and apply the project's network/URL security policy before playback; do not let a tenant URL bypass existing backend or Viewer security controls.
- Do not expose credentials embedded in URLs in logs, diagnostics or public Scene metadata.
- A stream URL and its configuration are metadata; they do not grant permission to access a private Scene or other tenant resources.

## Out of scope for v1

- Arbitrary-shaped audio volumes or separate X/Y/Z extents.
- Multiple anchors for one stream.
- Per-listener custom offsets.
- Occlusion, reverberation, sound propagation simulation or full acoustic modeling.
- Defining overlap arbitration or simultaneous-stream mixing.
- Changing SL parcel music settings or simulator-side audio behavior.

## Acceptance criteria

1. A tenant can configure one anchor, one cube edge length and one stream URL for a stream.
2. The Viewer evaluates the real SL Avatar position against the centered cube in the same region-local XYZ coordinate space.
3. Ground and Skybox streams can be configured independently, including at different Z elevations.
4. Moving into or out of the cube changes playback eligibility without changing any SL Avatar or simulator state.
5. Tests cover points inside, outside and exactly on each of the six cube faces, plus overlapping ground/Skybox cubes (with overlap arbitration left unimplemented until specified).
6. Invalid or unauthorized stream configuration fails safely and does not affect ordinary SL audio or Avatar behavior.
