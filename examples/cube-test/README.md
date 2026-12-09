# InRealm Cube Test Scene

This is the smallest useful static-model Scene Pack v1 fixture.

- `manifest.json` declares one static model.
- `assets/models/cube.gltf` is a self-contained glTF 2.0 asset; its geometry buffer is embedded as a data URI.
- The cube is 1 × 1 × 1 units, centered at the Scene origin, with a blue PBR material.
- No environment image, scripts, avatar, physics, or external assets are required.

The Scene Pack test suite validates this fixture and performs an export/import round trip:

    python -m unittest tests.scene_pack.test_scene_pack -v

To preview it in the web viewer, use the `/demo/cube` route added by the Web Scene Viewer workstream. That demo route is a renderer smoke test; it does not issue or validate a backend preview ticket.
