# InRealm2 Multi-Layer Terrain and Water Architecture

**Status:** Architecture decision  
**Scope:** InRealm2 Scene terrain, per-layer vertical bounds, water classification and Viewer rendering  
**Compatibility principle:** Reuse Second Life (SL) terrain editing and terrain-rendering foundations wherever practical; InRealm2 supplies multi-layer Scene management and water systems.

## 1. Core decisions

1. A Scene is an independent 3D space using InRealm XYZ coordinates. It is not constrained by an SL Region or Parcel boundary.
2. A Scene may contain multiple independently managed terrain layers.
3. Every terrain layer independently defines a horizontal reference plane (reference_plane_z), maximum depth below it (max_below), maximum height above it (max_above), its own terrain data/edit state, and its own water configuration/water level.
4. Terrain editing should retain SL's familiar terrain tools and workflows (Raise, Lower, Flatten, Smooth and terrain material painting) by adapting/reusing SL Terrain Core. Do not replace the SL terrain editor with a wholly new editor unless a concrete technical limitation requires it.
5. Water is a separate InRealm subsystem. It is not merely a terrain texture or a global Scene-wide water plane.
6. Water rendering type is determined by the water body's spatial/topological relationship to land:
   - Water inside a landmass / land area is rendered as river or lake.
   - Water around the outside of landmasses / along the exterior coastline is rendered as ocean.
7. The terrain-water resolver determines where terrain is submerged or exposed. The water renderer then uses the classified water-body type to select its visual treatment.

## 2. Per-layer vertical reference and bounds

Each terrain layer has its own independent horizontal reference plane and vertical limits. Example:

- reference_plane_z = 200 m
- max_below = 30 m
- max_above = 80 m
- valid terrain elevation range: 170 m through 280 m

Formulas:

- z_min = reference_plane_z - max_below
- z_max = reference_plane_z + max_above

For every terrain sample or generated terrain vertex: z_min <= terrain_z(x, y) <= z_max.

These values are independently configurable per layer. Changing one layer must not silently alter another layer's reference plane, bounds, terrain data or water configuration. Vertical ranges of different layers may overlap; overlap is not itself a request to merge the layers.

The reference plane is a vertical-space reference, not a requirement that the terrain surface be flat.

### Editing behavior

- Keep the SL-style terrain editing tools and brush interaction.
- Validate resulting terrain samples against the selected layer's bounds before committing an edit.
- Reject or visibly constrain out-of-range edits; never silently write invalid elevations.
- Show the reference plane, minimum elevation and maximum elevation in the layer inspector.
- Support independent layer visibility, edit lock, save/revision and undo/redo.

## 3. Per-layer water level and land/water resolution

Each terrain layer has an independent water configuration, including at minimum:

- enabled
- water_level_z
- water-body geometry / boundaries
- water-body classification and rendering profile references

For a terrain sample, define depth = water_level_z - terrain_z(x, y):

- depth > 0: terrain is below the water surface and may be submerged.
- depth = 0: terrain intersects the water surface; this contributes to the shoreline.
- depth < 0: terrain is above the water surface and is rendered as exposed land, not water-covered terrain.

Raising terrain above the configured water level exposes land automatically. Lowering terrain below the water level allows water to cover it. Terrain data is never deleted or overwritten by water.

Water level is independent from the terrain reference plane and from the terrain's min/max bounds. The editor should warn when a configured water level is outside the layer's vertical bounds, but the data model must not assume that the water surface equals the reference plane.

A layer may eventually contain multiple water bodies at the same or different elevations. Do not hard-code one continuous water surface for an entire layer.

## 4. Water-body classification and rendering policy

The classification rule is based on the relationship between a water body's boundary/connectivity and the land boundary, not merely on its elevation or shader.

### 4.1 Inland water: river and lake rendering

Water bodies located within a land area are inland water:

- **Lake:** a basin or water body substantially enclosed by land. Render with the lake profile, including shoreline transition and still/low-flow surface behavior by default.
- **River:** a channel-like water body running through land. Render with the river profile, including channel geometry, variable width and optional flow direction/speed.

A river may connect to a lake or to the ocean. At connection points, the system must maintain continuous geometry and avoid visible seams. The renderer may blend profiles near junctions, but the semantic water-body type remains explicit in Scene data.

### 4.2 Exterior water: ocean rendering

Water surrounding the exterior of landmasses, including water outside the outer coastline and between islands that belongs to the surrounding sea, is classified/rendered as ocean.

Ocean rendering uses the ocean profile: large-area surface treatment, waves, wind response, horizon continuity, and appropriate coastal/shallow-water transitions.

### 4.3 Classification precedence and explicit overrides

- Determine exterior ocean regions from Scene water topology and the exterior coastline / connected exterior water region.
- Determine enclosed inland basins as lakes.
- Determine channel-shaped inland water bodies as rivers.
- At river-mouth and lake-ocean connections, preserve the source water-body identity and create an explicit junction/transition.
- Allow an explicit authored classification override where topology alone is ambiguous (for example, an artificial canal, lagoon, reservoir or enclosed sea). Overrides must be stored in the Scene manifest and validated; they must not depend on fragile runtime visual guesses.
- Do not classify every water polygon that touches the Scene boundary as ocean automatically. Scene boundary semantics and water connectivity must be considered so that clipped or streamed tiles do not change classification.

## 5. Shoreline and underwater geometry

A dedicated shoreline resolver/runtime derives:

- land/water intersection contours;
- coastlines, lake shores and river banks;
- shallow-water bands and depth transitions;
- underwater terrain visibility;
- local geometry/material updates after terrain or water-level edits.

Water overlays terrain without modifying the underlying terrain source. Shoreline updates should be incremental and limited to affected chunks/regions.

## 6. SL Viewer integration boundary

Reuse SL foundations for:

- terrain editing interaction and familiar controls;
- terrain heightfield handling and terrain mesh generation where compatible;
- existing terrain material/texture workflows;
- shared GPU, texture and rendering infrastructure;
- SL Environment Layer for sky, sun, clouds and ambient environment.

Implement InRealm-specific adapters/runtime for:

- multiple terrain layers in one Scene;
- independent per-layer vertical bounds;
- independent per-layer water levels;
- multi-layer spatial queries and visibility;
- water-body topology and river/lake/ocean classification;
- InRealm water meshes, shoreline geometry and water shaders.

Do not assume the original SL single-region terrain representation can directly represent vertically overlapping terrain surfaces. Each InRealm terrain layer must have an independent terrain instance/data identity, with an adapter into the reusable SL terrain core. Do not force SL Region/Parcel ownership or SL avatar identity into InRealm Scene terrain semantics.

## 7. Suggested Scene data contract

Illustrative schema (not yet a finalized API or database migration):

~~~json
{
  "scene_id": "scene_001",
  "coordinate_system": "inrealm_xyz",
  "terrain_layers": [
    {
      "layer_id": "terrain_layer_02",
      "reference_plane_z": 200.0,
      "max_below": 30.0,
      "max_above": 80.0,
      "min_elevation": 170.0,
      "max_elevation": 280.0,
      "terrain_source": {
        "format": "sl_compatible_heightfield",
        "chunks": []
      },
      "water": {
        "enabled": true,
        "water_level_z": 220.0,
        "bodies": [
          {
            "water_id": "lake_01",
            "type": "lake",
            "boundary": [],
            "render_profile": "lake"
          },
          {
            "water_id": "river_01",
            "type": "river",
            "centerline": [],
            "width_profile": [],
            "render_profile": "river"
          },
          {
            "water_id": "ocean_01",
            "type": "ocean",
            "boundary": [],
            "render_profile": "ocean"
          }
        ]
      }
    }
  ]
}
~~~

The example illustrates the contract only. Production schema must define coordinate precision, chunk addressing, immutable revision/hash behavior, validation, streaming boundaries and migration compatibility before implementation.

## 8. Runtime responsibilities

- TerrainLayerManager: layer lifecycle, independent bounds and layer selection.
- SLTerrainAdapter: bridge to reusable SL terrain editing/data/mesh facilities.
- TerrainBoundsValidator: validate brush edits, imports and generated terrain.
- LayerWaterConfig: per-layer water settings and level.
- TerrainWaterResolver: derive submerged/exposed terrain and shoreline intersections.
- WaterBodyClassifier: classify ocean/lake/river using topology plus authored overrides.
- WaterRuntime: water body geometry, streaming and per-type simulation/render parameters.
- ShorelineRuntime: coast/bank geometry and shallow-water transitions.
- SceneSpatialIndex: 3D queries that can return multiple surfaces at the same XY coordinate.

## 9. Required validation scenarios

1. A layer with reference plane 200 m, max_below=30 m, max_above=80 m accepts terrain from 170 m through 280 m and rejects edits outside that range.
2. Changing one layer's reference plane or limits does not change any other layer.
3. Terrain raised above that layer's water level becomes exposed land; terrain lowered below it becomes submerged.
4. A lake fully or substantially enclosed by land uses lake rendering.
5. A channel crossing land uses river rendering and can connect continuously to a lake or ocean.
6. Water outside and surrounding the exterior coastline uses ocean rendering.
7. Multiple islands in one Scene share the exterior ocean region without misclassifying inland lakes.
8. Streaming/chunk boundaries do not change water classification or create shoreline seams.
9. Two terrain layers with overlapping vertical ranges remain independently editable and queryable.
10. SL Environment Layer continues to provide sky, sun, clouds and ambient environment while InRealm water uses its own rendering path.

## 10. Implementation order

1. Freeze the Scene manifest and per-layer vertical-bounds contract.
2. Implement independent terrain-layer identity and the SL terrain adapter.
3. Implement per-layer water-level configuration and terrain/water resolution.
4. Implement water-body topology and ocean/lake/river classification.
5. Implement shoreline and water rendering profiles.
6. Integrate the Viewer and validate multi-layer visibility, editing and rendering.
7. Add persistence, incremental replication, revisioning and performance tests.

This document records architecture decisions; it does not claim that the corresponding Viewer rendering or runtime implementation is already complete.
