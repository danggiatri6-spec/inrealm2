import json
import os
import tempfile
import unittest
import uuid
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
        response = self.client.post(f"/api/v1/scenes/{scene_id}/revisions", headers=self.auth, json={"manifest": manifest})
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


if __name__ == "__main__":
    unittest.main()
