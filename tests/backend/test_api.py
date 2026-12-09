import io
import json
import os
import tempfile
import unittest
import uuid
import zipfile
from pathlib import Path
from urllib.parse import urlparse

from fastapi.testclient import TestClient

from backend.app import create_app


OWNER_TOKEN = "test-owner-token"
SL_OWNER = "11111111-1111-4111-8111-111111111111"
VISITOR = "22222222-2222-4222-8222-222222222222"


class BackendApiTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        os.environ["INREALM_USER_TOKENS"] = json.dumps({OWNER_TOKEN: "owner-1"})
        self.app = create_app(Path(self.temp.name) / "test.sqlite3")
        self.client = TestClient(self.app)
        self.auth = {"Authorization": f"Bearer {OWNER_TOKEN}"}

    def tearDown(self):
        self.client.close()
        self.temp.cleanup()
        os.environ.pop("INREALM_USER_TOKENS", None)

    def create_published_scene(self, visibility="public"):
        response = self.client.post("/api/v1/scenes", headers=self.auth, json={
            "title": "Ocean Preview",
            "description": "Read-only test scene",
            "visibility": visibility,
        })
        self.assertEqual(response.status_code, 201)
        scene_id = response.json()["id"]
        manifest = {
            "format": "inrealm-scene-pack",
            "formatVersion": 1,
            "scene": {"id": scene_id, "title": "Ocean Preview"},
            "content": {"models": []},
        }
        revision = self.client.post(f"/api/v1/scenes/{scene_id}/revisions", headers=self.auth, json={"manifest": manifest})
        self.assertEqual(revision.status_code, 201)
        published = self.client.patch(f"/api/v1/scenes/{scene_id}", headers=self.auth, json={"status": "published"})
        self.assertEqual(published.status_code, 200)
        return scene_id

    def test_owner_authentication_required(self):
        response = self.client.post("/api/v1/scenes", json={"title": "No Auth"})
        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.json()["error"]["code"], "unauthorized")

    def test_create_scene_revision_and_save_as(self):
        scene_id = self.create_published_scene()
        copied = self.client.post(f"/api/v1/scenes/{scene_id}/duplicate", headers=self.auth, json={"title": "Copy"})
        self.assertEqual(copied.status_code, 201)
        self.assertNotEqual(copied.json()["id"], scene_id)
        fetched = self.client.get(f"/api/v1/scenes/{copied.json()['id']}", headers=self.auth)
        self.assertEqual(fetched.status_code, 200)
        self.assertEqual(fetched.json()["currentManifest"]["scene"]["sourceSceneId"], scene_id)

    def test_gateway_handoff_and_preview_ticket(self):
        scene_id = self.create_published_scene()
        gateway = self.client.post("/api/v1/sl/gateways", headers=self.auth, json={"sl_owner_id": SL_OWNER})
        self.assertEqual(gateway.status_code, 201)
        token = gateway.json()["gatewayToken"]
        gateway_id = gateway.json()["gatewayId"]
        binding = self.client.put(f"/api/v1/sl/gateways/{gateway_id}/binding", headers=self.auth, json={
            "scene_id": scene_id,
            "region_name": "Example Region",
            "region_corner": "<0, 0, 0>",
        })
        self.assertEqual(binding.status_code, 200)
        presence = self.client.post("/api/v1/sl/region-presence", headers={"X-InRealm-Gateway": token}, json={
            "region_name": "Example Region",
            "region_corner": "<0, 0, 0>",
            "gateway_owner_id": SL_OWNER,
            "avatar_id": VISITOR,
        })
        self.assertEqual(presence.status_code, 200)
        preview_path = urlparse(presence.json()["url"]).path
        preview = self.client.get("/api/v1" + preview_path)
        self.assertEqual(preview.status_code, 200)
        self.assertEqual(preview.json()["mode"], "read-only-preview")
        self.assertEqual(preview.json()["sceneId"], scene_id)

    def test_gateway_rotation_invalidates_old_credential(self):
        gateway = self.client.post("/api/v1/sl/gateways", headers=self.auth, json={"sl_owner_id": SL_OWNER}).json()
        rotated = self.client.post(f"/api/v1/sl/gateways/{gateway['gatewayId']}/rotate", headers=self.auth)
        self.assertEqual(rotated.status_code, 200)
        self.assertNotEqual(gateway["gatewayToken"], rotated.json()["gatewayToken"])
        invalid = self.client.post("/api/v1/sl/region-presence", headers={"X-InRealm-Gateway": gateway["gatewayToken"]}, json={
            "region_name": "Example Region",
            "region_corner": "<0, 0, 0>",
            "gateway_owner_id": SL_OWNER,
            "avatar_id": VISITOR,
        })
        self.assertEqual(invalid.status_code, 401)


    def test_revoked_gateway_invalidates_issued_preview_ticket(self):
        scene_id = self.create_published_scene()
        gateway = self.client.post("/api/v1/sl/gateways", headers=self.auth, json={"sl_owner_id": SL_OWNER}).json()
        self.client.put(f"/api/v1/sl/gateways/{gateway['gatewayId']}/binding", headers=self.auth, json={
            "scene_id": scene_id, "region_name": "Example Region", "region_corner": "<0, 0, 0>"
        })
        presence = self.client.post("/api/v1/sl/region-presence", headers={"X-InRealm-Gateway": gateway["gatewayToken"]}, json={
            "region_name": "Example Region", "region_corner": "<0, 0, 0>",
            "gateway_owner_id": SL_OWNER, "avatar_id": VISITOR
        })
        preview_path = urlparse(presence.json()["url"]).path
        revoked = self.client.delete(f"/api/v1/sl/gateways/{gateway['gatewayId']}", headers=self.auth)
        self.assertEqual(revoked.status_code, 204)
        self.assertEqual(self.client.get("/api/v1" + preview_path).status_code, 404)


    def test_revision_rejects_non_finite_manifest_values(self):
        created = self.client.post("/api/v1/scenes", headers=self.auth, json={"title": "Invalid"})
        scene_id = created.json()["id"]
        manifest = {
            "format": "inrealm-scene-pack", "formatVersion": 1,
            "scene": {"id": scene_id, "title": "Invalid"},
            "content": {"environment": {"type": "equirectangular", "image": "assets/environment/sky.jpg", "exposure": float("nan")}}
        }
        response = self.client.post(
            f"/api/v1/scenes/{scene_id}/revisions",
            headers={**self.auth, "Content-Type": "application/json"},
            content=json.dumps({"manifest": manifest}, allow_nan=True),
        )
        self.assertEqual(response.status_code, 422)
        self.assertEqual(response.json()["error"]["code"], "invalid_manifest")

    def test_scene_isolation_between_owners(self):
        scene_id = self.create_published_scene()
        os.environ["INREALM_USER_TOKENS"] = json.dumps({OWNER_TOKEN: "another-owner"})
        response = self.client.get(f"/api/v1/scenes/{scene_id}", headers=self.auth)
        self.assertEqual(response.status_code, 404)


    def test_presence_rate_limit(self):
        scene_id = self.create_published_scene()
        gateway = self.client.post("/api/v1/sl/gateways", headers=self.auth, json={"sl_owner_id": SL_OWNER}).json()
        self.client.put(f"/api/v1/sl/gateways/{gateway['gatewayId']}/binding", headers=self.auth, json={
            "scene_id": scene_id, "region_name": "Example Region", "region_corner": "<0, 0, 0>"
        })
        headers = {"X-InRealm-Gateway": gateway["gatewayToken"]}
        payload = {"region_name": "Example Region", "region_corner": "<0, 0, 0>",
                   "gateway_owner_id": SL_OWNER, "avatar_id": VISITOR}
        self.assertEqual(self.client.post("/api/v1/sl/region-presence", headers=headers, json=payload).status_code, 200)
        limited = self.client.post("/api/v1/sl/region-presence", headers=headers, json=payload)
        self.assertEqual(limited.status_code, 429)
        self.assertEqual(limited.json()["error"]["code"], "rate_limited")

    def test_region_binding_change_invalidates_old_ticket(self):
        first_scene = self.create_published_scene()
        second_scene = self.create_published_scene()
        gateway = self.client.post("/api/v1/sl/gateways", headers=self.auth, json={"sl_owner_id": SL_OWNER}).json()
        gateway_id = gateway["gatewayId"]
        self.client.put(f"/api/v1/sl/gateways/{gateway_id}/binding", headers=self.auth, json={
            "scene_id": first_scene, "region_name": "Example Region", "region_corner": "<0, 0, 0>"
        })
        presence = self.client.post("/api/v1/sl/region-presence", headers={"X-InRealm-Gateway": gateway["gatewayToken"]}, json={
            "region_name": "Example Region", "region_corner": "<0, 0, 0>",
            "gateway_owner_id": SL_OWNER, "avatar_id": VISITOR
        })
        preview_path = urlparse(presence.json()["url"]).path
        self.client.put(f"/api/v1/sl/gateways/{gateway_id}/binding", headers=self.auth, json={
            "scene_id": second_scene, "region_name": "Example Region", "region_corner": "<0, 0, 0>"
        })
        self.assertEqual(self.client.get("/api/v1" + preview_path).status_code, 404)

    def test_private_scene_cannot_be_exposed_by_region_gateway(self):
        scene_id = self.create_published_scene(visibility="private")
        gateway = self.client.post("/api/v1/sl/gateways", headers=self.auth, json={"sl_owner_id": SL_OWNER}).json()
        self.client.put(f"/api/v1/sl/gateways/{gateway['gatewayId']}/binding", headers=self.auth, json={
            "scene_id": scene_id, "region_name": "Example Region", "region_corner": "<0, 0, 0>"
        })
        response = self.client.post("/api/v1/sl/region-presence", headers={"X-InRealm-Gateway": gateway["gatewayToken"]}, json={
            "region_name": "Example Region", "region_corner": "<0, 0, 0>",
            "gateway_owner_id": SL_OWNER, "avatar_id": VISITOR
        })
        self.assertEqual(response.status_code, 404)


    def test_parcel_panorama_binding_resolves_exact_sl_parcel(self):
        scene_id = self.create_published_scene()
        identity = {
            "grid_id": "agni",
            "region_id": "33333333-3333-4333-8333-333333333333",
            "region_handle": 1099511627776,
            "parcel_id": "44444444-4444-4444-8444-444444444444",
        }
        binding = self.client.put("/api/v1/sl/parcels/panorama-binding", headers=self.auth, json={
            **identity, "scene_id": scene_id, "active": True,
        })
        self.assertEqual(binding.status_code, 200)
        self.assertEqual(binding.json()["revision"], 1)

        resolved = self.client.get("/api/v1/sl/parcels/panorama/resolve", headers=self.auth, params=identity)
        self.assertEqual(resolved.status_code, 200)
        self.assertEqual(resolved.json()["presentationMode"], "panorama")
        self.assertEqual(resolved.json()["sceneId"], scene_id)
        self.assertEqual(resolved.json()["bindingRevision"], 1)
        self.assertEqual(resolved.json()["assetDelivery"]["status"], "assets_not_uploaded")

        wrong_parcel = self.client.get("/api/v1/sl/parcels/panorama/resolve", headers=self.auth, params={
            **identity, "parcel_id": "55555555-5555-4555-8555-555555555555",
        })
        self.assertEqual(wrong_parcel.status_code, 404)

        updated = self.client.put("/api/v1/sl/parcels/panorama-binding", headers=self.auth, json={
            **identity, "scene_id": scene_id, "active": False,
        })
        self.assertEqual(updated.status_code, 200)
        self.assertEqual(updated.json()["revision"], 2)
        inactive = self.client.get("/api/v1/sl/parcels/panorama/resolve", headers=self.auth, params=identity)
        self.assertEqual(inactive.status_code, 404)

    def test_private_parcel_panorama_is_owner_scoped(self):
        scene_id = self.create_published_scene(visibility="private")
        identity = {
            "grid_id": "agni",
            "region_id": "66666666-6666-4666-8666-666666666666",
            "region_handle": 2199023255552,
            "parcel_id": "77777777-7777-4777-8777-777777777777",
        }
        self.client.put("/api/v1/sl/parcels/panorama-binding", headers=self.auth, json={
            **identity, "scene_id": scene_id, "active": True,
        })
        os.environ["INREALM_USER_TOKENS"] = json.dumps({OWNER_TOKEN: "other-owner"})
        denied = self.client.get("/api/v1/sl/parcels/panorama/resolve", headers=self.auth, params=identity)
        self.assertEqual(denied.status_code, 403)
        self.assertEqual(denied.json()["error"]["code"], "scene_forbidden")

    def test_public_parcel_panorama_resolves_without_owner_credentials(self):
        scene_id = self.create_published_scene(visibility="public")
        identity = {
            "grid_id": "agni",
            "region_id": "88888888-8888-4888-8888-888888888888",
            "region_handle": 3298534883328,
            "parcel_id": "99999999-9999-4999-8999-999999999999",
        }
        self.client.put("/api/v1/sl/parcels/panorama-binding", headers=self.auth, json={
            **identity, "scene_id": scene_id, "active": True,
        })
        resolved = self.client.get("/api/v1/sl/parcels/panorama/resolve", params=identity)
        self.assertEqual(resolved.status_code, 200)
        self.assertEqual(resolved.json()["sceneId"], scene_id)

    def test_private_parcel_panorama_requires_matching_owner_credentials(self):
        scene_id = self.create_published_scene(visibility="private")
        identity = {
            "grid_id": "agni",
            "region_id": "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa",
            "region_handle": 4398046511104,
            "parcel_id": "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb",
        }
        self.client.put("/api/v1/sl/parcels/panorama-binding", headers=self.auth, json={
            **identity, "scene_id": scene_id, "active": True,
        })
        anonymous = self.client.get("/api/v1/sl/parcels/panorama/resolve", params=identity)
        self.assertEqual(anonymous.status_code, 403)
        self.assertEqual(anonymous.json()["error"]["code"], "scene_forbidden")

    def test_revision_rejects_scene_pack_invalid_asset_path(self):
        created = self.client.post("/api/v1/scenes", headers=self.auth, json={"title": "Unsafe path"})
        scene_id = created.json()["id"]
        manifest = {
            "format": "inrealm-scene-pack", "formatVersion": 1,
            "scene": {"id": scene_id, "title": "Unsafe path"},
            "content": {"models": [{"id": "chair", "asset": "../../outside.glb"}]},
        }
        response = self.client.post(
            f"/api/v1/scenes/{scene_id}/revisions", headers=self.auth, json={"manifest": manifest}
        )
        self.assertEqual(response.status_code, 422)
        self.assertEqual(response.json()["error"]["code"], "invalid_manifest")


    def test_scene_pack_upload_and_ticket_scoped_asset_delivery(self):
        created = self.client.post("/api/v1/scenes", headers=self.auth, json={
            "title": "Asset Delivery", "visibility": "public",
        })
        scene_id = created.json()["id"]
        manifest = {
            "format": "inrealm-scene-pack", "formatVersion": 1,
            "scene": {"id": scene_id, "title": "Asset Delivery"},
            "content": {"models": [{"id": "cube", "asset": "assets/models/cube.gltf"}]},
        }
        revision = self.client.post(
            f"/api/v1/scenes/{scene_id}/revisions", headers=self.auth, json={"manifest": manifest}
        )
        self.assertEqual(revision.status_code, 201)
        pack = io.BytesIO()
        with zipfile.ZipFile(pack, "w", compression=zipfile.ZIP_DEFLATED) as archive:
            archive.writestr("manifest.json", json.dumps(manifest))
            archive.writestr("assets/models/cube.gltf", json.dumps({
                "asset": {"version": "2.0"}, "scene": 0, "scenes": [{"nodes": []}],
            }))
        uploaded = self.client.post(
            f"/api/v1/scenes/{scene_id}/revisions/1/pack",
            headers={**self.auth, "Content-Type": "application/zip"},
            content=pack.getvalue(),
        )
        self.assertEqual(uploaded.status_code, 201, uploaded.text)
        self.assertEqual(uploaded.json()["assetCount"], 1)
        self.assertTrue(uploaded.json()["immutable"])
        duplicate_upload = self.client.post(
            f"/api/v1/scenes/{scene_id}/revisions/1/pack",
            headers={**self.auth, "Content-Type": "application/zip"},
            content=pack.getvalue(),
        )
        self.assertEqual(duplicate_upload.status_code, 409)

        published = self.client.patch(
            f"/api/v1/scenes/{scene_id}", headers=self.auth, json={"status": "published"}
        )
        self.assertEqual(published.status_code, 200)
        gateway = self.client.post("/api/v1/sl/gateways", headers=self.auth, json={"sl_owner_id": SL_OWNER}).json()
        self.client.put(f"/api/v1/sl/gateways/{gateway['gatewayId']}/binding", headers=self.auth, json={
            "scene_id": scene_id, "region_name": "Asset Region", "region_corner": "<0, 0, 0>",
        })
        presence = self.client.post("/api/v1/sl/region-presence", headers={
            "X-InRealm-Gateway": gateway["gatewayToken"],
        }, json={
            "region_name": "Asset Region", "region_corner": "<0, 0, 0>",
            "gateway_owner_id": SL_OWNER, "avatar_id": VISITOR,
        })
        ticket = urlparse(presence.json()["url"]).path.rsplit("/", 1)[-1]
        bootstrap = self.client.get(f"/api/v1/preview/{ticket}")
        self.assertEqual(bootstrap.status_code, 200)
        asset_url = bootstrap.json()["assetBaseUrl"] + "assets/models/cube.gltf"
        asset_path = urlparse(asset_url).path
        fetched = self.client.get(asset_path)
        self.assertEqual(fetched.status_code, 200)
        self.assertEqual(json.loads(fetched.content)["asset"]["version"], "2.0")
        unreferenced = self.client.get(f"/api/v1/preview/{ticket}/assets/private/secret.txt")
        self.assertEqual(unreferenced.status_code, 404)

    def test_scene_pack_upload_rejects_manifest_mismatch(self):
        created = self.client.post("/api/v1/scenes", headers=self.auth, json={"title": "Pack mismatch"})
        scene_id = created.json()["id"]
        manifest = {
            "format": "inrealm-scene-pack", "formatVersion": 1,
            "scene": {"id": scene_id, "title": "Pack mismatch"},
            "content": {"models": []},
        }
        self.client.post(f"/api/v1/scenes/{scene_id}/revisions", headers=self.auth, json={"manifest": manifest})
        altered = dict(manifest)
        altered["scene"] = {"id": scene_id, "title": "Different"}
        pack = io.BytesIO()
        with zipfile.ZipFile(pack, "w") as archive:
            archive.writestr("manifest.json", json.dumps(altered))
        response = self.client.post(
            f"/api/v1/scenes/{scene_id}/revisions/1/pack",
            headers={**self.auth, "Content-Type": "application/zip"},
            content=pack.getvalue(),
        )
        self.assertEqual(response.status_code, 422)
        self.assertEqual(response.json()["error"]["code"], "revision_manifest_mismatch")


    def test_viewer_parcel_resolution_issues_scoped_asset_grant(self):
        created = self.client.post("/api/v1/scenes", headers=self.auth, json={
            "title": "Native Viewer Panorama", "visibility": "public",
        })
        scene_id = created.json()["id"]
        manifest = {
            "format": "inrealm-scene-pack", "formatVersion": 1,
            "scene": {"id": scene_id, "title": "Native Viewer Panorama"},
            "content": {
                "environment": {"type": "equirectangular", "image": "assets/environment/sky.webp"},
                "models": [],
            },
        }
        saved = self.client.post(
            f"/api/v1/scenes/{scene_id}/revisions", headers=self.auth, json={"manifest": manifest}
        )
        self.assertEqual(saved.status_code, 201)
        webp = b"RIFF" + (16).to_bytes(4, "little") + b"WEBP" + b"VP8 " + b"\x00" * 8
        pack = io.BytesIO()
        with zipfile.ZipFile(pack, "w") as archive:
            archive.writestr("manifest.json", json.dumps(manifest))
            archive.writestr("assets/environment/sky.webp", webp)
        uploaded = self.client.post(
            f"/api/v1/scenes/{scene_id}/revisions/1/pack",
            headers={**self.auth, "Content-Type": "application/zip"},
            content=pack.getvalue(),
        )
        self.assertEqual(uploaded.status_code, 201, uploaded.text)
        self.client.patch(f"/api/v1/scenes/{scene_id}", headers=self.auth, json={"status": "published"})
        identity = {
            "grid_id": "agni",
            "region_id": "cccccccc-cccc-4ccc-8ccc-cccccccccccc",
            "region_handle": 5497558138880,
            "parcel_id": "dddddddd-dddd-4ddd-8ddd-dddddddddddd",
        }
        self.client.put("/api/v1/sl/parcels/panorama-binding", headers=self.auth, json={
            **identity, "scene_id": scene_id, "active": True,
        })
        resolved = self.client.get("/api/v1/sl/parcels/panorama/resolve", params=identity)
        self.assertEqual(resolved.status_code, 200)
        delivery = resolved.json()["assetDelivery"]
        self.assertEqual(delivery["status"], "ready")
        self.assertEqual(delivery["scope"], "single-parcel-scene-revision")
        self.assertTrue(delivery["panoramaAssetUri"].startswith("https://"))
        asset_path = urlparse(delivery["panoramaAssetUri"]).path
        fetched = self.client.get(asset_path)
        self.assertEqual(fetched.status_code, 200)
        self.assertEqual(fetched.content, webp)
        grant = delivery["assetBaseUrl"].split("/api/v1/viewer/assets/", 1)[1].split("/", 1)[0]
        denied = self.client.get(f"/api/v1/viewer/assets/{grant}/private/not-referenced.bin")
        self.assertEqual(denied.status_code, 404)

        self.client.put("/api/v1/sl/parcels/panorama-binding", headers=self.auth, json={
            **identity, "scene_id": scene_id, "active": False,
        })
        revoked = self.client.get(asset_path)
        self.assertEqual(revoked.status_code, 404)

    def test_viewer_parcel_resolve_does_not_issue_grant_before_pack_upload(self):
        scene_id = self.client.post("/api/v1/scenes", headers=self.auth, json={
            "title": "Not Uploaded", "visibility": "public",
        }).json()["id"]
        manifest = {
            "format": "inrealm-scene-pack", "formatVersion": 1,
            "scene": {"id": scene_id, "title": "Not Uploaded"},
            "content": {"environment": {"type": "equirectangular", "image": "assets/environment/sky.webp"}},
        }
        self.client.post(f"/api/v1/scenes/{scene_id}/revisions", headers=self.auth, json={"manifest": manifest})
        self.client.patch(f"/api/v1/scenes/{scene_id}", headers=self.auth, json={"status": "published"})
        identity = {
            "grid_id": "agni",
            "region_id": "eeeeeeee-eeee-4eee-8eee-eeeeeeeeeeee",
            "region_handle": 6597069766656,
            "parcel_id": "ffffffff-ffff-4fff-8fff-ffffffffffff",
        }
        self.client.put("/api/v1/sl/parcels/panorama-binding", headers=self.auth, json={
            **identity, "scene_id": scene_id, "active": True,
        })
        resolved = self.client.get("/api/v1/sl/parcels/panorama/resolve", params=identity)
        self.assertEqual(resolved.status_code, 200)
        self.assertEqual(resolved.json()["assetDelivery"]["status"], "assets_not_uploaded")

if __name__ == "__main__":
    unittest.main()
