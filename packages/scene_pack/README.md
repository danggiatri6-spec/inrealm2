# InRealm2 Scene Pack v1

This package provides standard-library-only Scene Pack manifest validation, ZIP export/import, and Save As metadata duplication.

## API

```python
from packages.scene_pack import export_pack, import_pack, duplicate_manifest

export_pack(manifest, asset_root="workspace", output_path="ocean.inrealm")
imported_manifest = import_pack("ocean.inrealm", destination="imported-scene")
copy_manifest = duplicate_manifest(manifest, "scene_copy", title="Ocean Retreat Copy")
```

- The pack is a ZIP archive containing `manifest.json` and only referenced assets.
- Import requires an empty destination and never overwrites existing files. Validation is completed before extracted files are written.
- Import rejects unsafe paths, duplicate entries, symlinks, unsupported formats, oversized members/archives, and excessive compression ratios.
- The v1 reader supports static glTF 2.0 (.gltf/.glb) assets and does not execute scripts or runtime code. JSON glTF resources must be embedded as data URIs; external URLs and sidecar files are rejected. GLB is preferred.
- Environment image dimensions are checked for 2:1 when the image format parser can determine them; the viewer must still report unsupported/corrupt image content.
- Optional `content.spatial` declares the SL Region Z-up coordinate system, Region dimensions, origin offset, rotation, and explicit water height. Optional `content.water` and `content.weather` declare bounded shader parameters; the panorama remains under `content.environment`.
- The Go private Scene Origin v2 contract has a single `scene_file`, whereas Scene Pack can contain multiple model GLBs and an environment panorama. A publishing adapter must bundle/convert those assets or a future Origin contract must support an asset list; the current fields do not imply that conversion is already implemented.
- Limits are defined in `inrealm_scene_pack.py` and can be overridden only through a reviewed contract change.
