import json
import struct
import tempfile
import unittest
import zipfile
from pathlib import Path

from packages.scene_pack.inrealm_scene_pack import (
    ScenePackError,
    duplicate_manifest,
    export_pack,
    import_pack,
    validate_manifest,
)


def sample_manifest():
    return {
        "format": "inrealm-scene-pack",
        "formatVersion": 1,
        "scene": {"id": "scene_test", "title": "Test Scene"},
        "content": {
            "models": [{
                "id": "chair",
                "asset": "assets/models/chair.glb",
                "position": [0, 0, 0],
                "rotation": [0, 0, 0, 1],
                "scale": [1, 1, 1],
            }]
        },
    }


def minimal_glb():
    return b"glTF" + struct.pack("<II", 2, 12)


class ScenePackTests(unittest.TestCase):
    def test_manifest_returns_referenced_assets(self):
        self.assertEqual(validate_manifest(sample_manifest()), {"assets/models/chair.glb"})

    def test_rejects_parent_traversal(self):
        manifest = sample_manifest()
        manifest["content"]["models"][0]["asset"] = "../../outside.glb"
        with self.assertRaises(ScenePackError):
            validate_manifest(manifest)

    def test_rejects_url_asset_path(self):
        manifest = sample_manifest()
        manifest["content"]["models"][0]["asset"] = "https://example.com/chair.glb"
        with self.assertRaises(ScenePackError):
            validate_manifest(manifest)

    def test_rejects_unsupported_version(self):
        manifest = sample_manifest()
        manifest["formatVersion"] = 2
        with self.assertRaises(ScenePackError):
            validate_manifest(manifest)

    def test_save_as_changes_identity_and_preserves_source(self):
        source = sample_manifest()
        copied = duplicate_manifest(source, "scene_copy", title="Copy")
        self.assertEqual(source["scene"]["id"], "scene_test")
        self.assertEqual(copied["scene"]["id"], "scene_copy")
        self.assertEqual(copied["scene"]["sourceSceneId"], "scene_test")
        self.assertEqual(copied["scene"]["title"], "Copy")

    def test_round_trip_export_import(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            assets = root / "assets"
            (assets / "assets/models").mkdir(parents=True)
            (assets / "assets/models/chair.glb").write_bytes(minimal_glb())
            archive = root / "test.inrealm"
            export_pack(sample_manifest(), assets, archive)
            destination = root / "imported"
            result = import_pack(archive, destination)
            self.assertEqual(result["scene"]["id"], "scene_test")
            self.assertEqual((destination / "assets/models/chair.glb").read_bytes(), minimal_glb())

    def test_import_rejects_zip_slip(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            archive = root / "bad.inrealm"
            with zipfile.ZipFile(archive, "w") as zf:
                zf.writestr("manifest.json", json.dumps(sample_manifest()))
                zf.writestr("../escape.txt", "not allowed")
            with self.assertRaises(ScenePackError):
                import_pack(archive, root / "out")
            self.assertFalse((root / "escape.txt").exists())

    def test_import_never_overwrites_destination(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            destination = root / "out"
            destination.mkdir()
            (destination / "keep.txt").write_text("keep")
            archive = root / "empty.zip"
            with zipfile.ZipFile(archive, "w") as zf:
                zf.writestr("manifest.json", "{}")
            with self.assertRaises(ScenePackError):
                import_pack(archive, destination)
            self.assertEqual((destination / "keep.txt").read_text(), "keep")


if __name__ == "__main__":
    unittest.main()
