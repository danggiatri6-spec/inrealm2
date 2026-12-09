"""API regression tests for Scene publishing and SL region handoff."""
from __future__ import annotations

import unittest

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from backend.app import security
from backend.app.database import Base, get_db
from backend.app.main import app


class BackendLifecycleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.engine = create_engine(
            "sqlite://",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        cls.Session = sessionmaker(bind=cls.engine, autoflush=False, autocommit=False)
        Base.metadata.create_all(bind=cls.engine)

        def override_get_db():
            db = cls.Session()
            try:
                yield db
            finally:
                db.close()

        app.dependency_overrides[get_db] = override_get_db
        cls.previous_owner_key = security.OWNER_API_KEY
        security.OWNER_API_KEY = "backend-test-owner-key"
        cls.client = TestClient(app)

    @classmethod
    def tearDownClass(cls):
        app.dependency_overrides.clear()
        security.OWNER_API_KEY = cls.previous_owner_key
        Base.metadata.drop_all(bind=cls.engine)
        cls.engine.dispose()

    def setUp(self):
        Base.metadata.drop_all(bind=self.engine)
        Base.metadata.create_all(bind=self.engine)

    def owner_headers(self):
        return {"X-API-Key": "backend-test-owner-key"}

    def test_scene_cannot_be_published_before_first_revision(self):
        created = self.client.post(
            "/api/v1/scenes",
            headers=self.owner_headers(),
            json={"title": "Draft Scene"},
        )
        self.assertEqual(created.status_code, 201, created.text)
        scene_id = created.json()["id"]

        published = self.client.patch(
            f"/api/v1/scenes/{scene_id}",
            headers=self.owner_headers(),
            json={"status": "published"},
        )
        self.assertEqual(published.status_code, 409, published.text)
        self.assertEqual(published.json()["detail"], "Create a valid revision before publishing")

    def test_region_binding_rejects_duplicate_enabled_mapping(self):
        scene = self.client.post(
            "/api/v1/scenes",
            headers=self.owner_headers(),
            json={"title": "Region Scene"},
        )
        gateway = self.client.post(
            "/api/v1/gateways",
            headers=self.owner_headers(),
            json={"label": "Test gateway"},
        )
        self.assertEqual(scene.status_code, 201, scene.text)
        self.assertEqual(gateway.status_code, 201, gateway.text)
        payload = {
            "gateway_id": gateway.json()["id"],
            "scene_id": scene.json()["id"],
            "region_name": "Test Region",
            "region_corner": "<128, 128, 0>",
            "enabled": True,
        }
        first = self.client.post("/api/v1/bindings", headers=self.owner_headers(), json=payload)
        second = self.client.post("/api/v1/bindings", headers=self.owner_headers(), json=payload)
        self.assertEqual(first.status_code, 201, first.text)
        self.assertEqual(second.status_code, 409, second.text)

    def test_region_presence_requires_exact_bound_region_and_ticket_is_single_use(self):
        scene = self.client.post(
            "/api/v1/scenes",
            headers=self.owner_headers(),
            json={"title": "Published Scene", "visibility": "public"},
        )
        self.assertEqual(scene.status_code, 201, scene.text)
        scene_id = scene.json()["id"]

        manifest = {
            "format": "inrealm-scene-pack",
            "formatVersion": 1,
            "scene": {"id": scene_id, "title": "Published Scene"},
            "content": {"models": []},
        }
        revision = self.client.post(
            f"/api/v1/scenes/{scene_id}/revisions",
            headers=self.owner_headers(),
            json={"manifest": manifest},
        )
        self.assertEqual(revision.status_code, 201, revision.text)
        publish = self.client.patch(
            f"/api/v1/scenes/{scene_id}",
            headers=self.owner_headers(),
            json={"status": "published"},
        )
        self.assertEqual(publish.status_code, 200, publish.text)

        gateway = self.client.post(
            "/api/v1/gateways",
            headers=self.owner_headers(),
            json={"label": "Region gateway"},
        )
        self.assertEqual(gateway.status_code, 201, gateway.text)
        gateway_token = gateway.json()["token"]
        binding = self.client.post(
            "/api/v1/bindings",
            headers=self.owner_headers(),
            json={
                "gateway_id": gateway.json()["id"],
                "scene_id": scene_id,
                "region_name": "Exact Region",
                "region_corner": "<256, 512, 0>",
                "enabled": True,
            },
        )
        self.assertEqual(binding.status_code, 201, binding.text)

        gateway_headers = {"X-InRealm-Gateway": gateway_token}
        wrong_region = self.client.post(
            "/api/v1/sl/region-presence",
            headers=gateway_headers,
            json={
                "region_name": "Different Region",
                "region_corner": "<256, 512, 0>",
                "gateway_owner_id": "00000000-0000-0000-0000-000000000001",
                "avatar_id": "00000000-0000-0000-0000-000000000002",
            },
        )
        self.assertEqual(wrong_region.status_code, 404, wrong_region.text)

        presence = self.client.post(
            "/api/v1/sl/region-presence",
            headers=gateway_headers,
            json={
                "region_name": "Exact Region",
                "region_corner": "<256, 512, 0>",
                "gateway_owner_id": "00000000-0000-0000-0000-000000000001",
                "avatar_id": "00000000-0000-0000-0000-000000000002",
            },
        )
        self.assertEqual(presence.status_code, 200, presence.text)
        ticket = presence.json()["url"].rsplit("/", 1)[-1]

        first_bootstrap = self.client.get(f"/api/v1/preview/{ticket}")
        second_bootstrap = self.client.get(f"/api/v1/preview/{ticket}")
        self.assertEqual(first_bootstrap.status_code, 200, first_bootstrap.text)
        self.assertEqual(second_bootstrap.status_code, 404, second_bootstrap.text)


    def test_exact_parcel_binding_is_unique_and_reactivatable(self):
        scene = self.client.post(
            "/api/v1/scenes",
            headers=self.owner_headers(),
            json={"title": "Parcel Scene"},
        )
        self.assertEqual(scene.status_code, 201, scene.text)
        payload = {
            "grid_id": "secondlife-main",
            "region_id": "11111111-1111-1111-1111-111111111111",
            "region_handle": "0x1000200000000",
            "parcel_id": "22222222-2222-2222-2222-222222222222",
            "parcel_local_id": 17,
            "scene_id": scene.json()["id"],
        }
        first = self.client.post(
            "/api/v1/parcels/bindings",
            headers=self.owner_headers(),
            json=payload,
        )
        self.assertEqual(first.status_code, 201, first.text)
        duplicate = self.client.post(
            "/api/v1/parcels/bindings",
            headers=self.owner_headers(),
            json=payload,
        )
        self.assertEqual(duplicate.status_code, 409, duplicate.text)

        disabled = self.client.patch(
            f"/api/v1/parcels/bindings/{first.json()['id']}",
            headers=self.owner_headers(),
            json={"enabled": False},
        )
        self.assertEqual(disabled.status_code, 200, disabled.text)
        reactivated = self.client.post(
            "/api/v1/parcels/bindings",
            headers=self.owner_headers(),
            json=payload,
        )
        self.assertEqual(reactivated.status_code, 201, reactivated.text)
        self.assertEqual(reactivated.json()["id"], first.json()["id"])


    def test_lsl_gateway_cannot_preview_private_scene(self):
        scene = self.client.post(
            "/api/v1/scenes",
            headers=self.owner_headers(),
            json={"title": "Private Scene", "visibility": "private"},
        )
        self.assertEqual(scene.status_code, 201, scene.text)
        scene_id = scene.json()["id"]
        manifest = {
            "format": "inrealm-scene-pack",
            "formatVersion": 1,
            "scene": {"id": scene_id, "title": "Private Scene"},
            "content": {"models": []},
        }
        revision = self.client.post(
            f"/api/v1/scenes/{scene_id}/revisions",
            headers=self.owner_headers(),
            json={"manifest": manifest},
        )
        self.assertEqual(revision.status_code, 201, revision.text)
        publish = self.client.patch(
            f"/api/v1/scenes/{scene_id}",
            headers=self.owner_headers(),
            json={"status": "published"},
        )
        self.assertEqual(publish.status_code, 200, publish.text)
        gateway = self.client.post(
            "/api/v1/gateways",
            headers=self.owner_headers(),
            json={"label": "Private Scene gateway"},
        )
        self.assertEqual(gateway.status_code, 201, gateway.text)
        binding = self.client.post(
            "/api/v1/bindings",
            headers=self.owner_headers(),
            json={
                "gateway_id": gateway.json()["id"],
                "scene_id": scene_id,
                "region_name": "Private Region",
                "region_corner": "<768, 768, 0>",
                "enabled": True,
            },
        )
        self.assertEqual(binding.status_code, 201, binding.text)
        response = self.client.post(
            "/api/v1/sl/region-presence",
            headers={"X-InRealm-Gateway": gateway.json()["token"]},
            json={
                "region_name": "Private Region",
                "region_corner": "<768, 768, 0>",
                "gateway_owner_id": "00000000-0000-0000-0000-000000000001",
                "avatar_id": "00000000-0000-0000-0000-000000000002",
            },
        )
        self.assertEqual(response.status_code, 403, response.text)


    def test_exact_parcel_panorama_resolve_requires_scoped_credential(self):
        scene = self.client.post(
            "/api/v1/scenes",
            headers=self.owner_headers(),
            json={"title": "Panorama Scene", "visibility": "private"},
        )
        self.assertEqual(scene.status_code, 201, scene.text)
        scene_id = scene.json()["id"]

        upload = self.client.put(
            f"/api/v1/scenes/{scene_id}/assets/assets/environment/panorama.png",
            headers=self.owner_headers(),
            files={"file": ("panorama.png", b"test-panorama-bytes", "image/png")},
        )
        self.assertEqual(upload.status_code, 200, upload.text)

        manifest = {
            "format": "inrealm-scene-pack",
            "formatVersion": 1,
            "scene": {"id": scene_id, "title": "Panorama Scene"},
            "content": {
                "environment": {
                    "type": "equirectangular",
                    "image": "assets/environment/panorama.png",
                    "rotationDegrees": 12,
                    "exposure": 1.25,
                },
                "models": [],
            },
        }
        revision = self.client.post(
            f"/api/v1/scenes/{scene_id}/revisions",
            headers=self.owner_headers(),
            json={"manifest": manifest},
        )
        self.assertEqual(revision.status_code, 201, revision.text)
        publish = self.client.patch(
            f"/api/v1/scenes/{scene_id}",
            headers=self.owner_headers(),
            json={"status": "published"},
        )
        self.assertEqual(publish.status_code, 200, publish.text)

        identity = {
            "grid_id": "secondlife-main",
            "region_id": "33333333-3333-3333-3333-333333333333",
            "region_handle": "0x1000200000000",
            "parcel_id": "44444444-4444-4444-4444-444444444444",
            "parcel_local_id": 23,
            "scene_id": scene_id,
        }
        binding = self.client.post(
            "/api/v1/parcels/bindings",
            headers=self.owner_headers(),
            json=identity,
        )
        self.assertEqual(binding.status_code, 201, binding.text)
        credential = self.client.post(
            f"/api/v1/parcels/bindings/{binding.json()['id']}/viewer-credential",
            headers=self.owner_headers(),
        )
        self.assertEqual(credential.status_code, 200, credential.text)
        token = credential.json()["token"]

        resolve_body = {key: identity[key] for key in (
            "grid_id", "region_id", "region_handle", "parcel_id", "parcel_local_id"
        )}
        missing_token = self.client.post(
            "/api/v1/sl/parcels/panorama/resolve",
            json=resolve_body,
        )
        self.assertEqual(missing_token.status_code, 401, missing_token.text)

        wrong_parcel = dict(resolve_body, parcel_local_id=24)
        denied = self.client.post(
            "/api/v1/sl/parcels/panorama/resolve",
            headers={"X-InRealm-Parcel-Token": token},
            json=wrong_parcel,
        )
        self.assertEqual(denied.status_code, 404, denied.text)

        resolved = self.client.post(
            "/api/v1/sl/parcels/panorama/resolve",
            headers={"X-InRealm-Parcel-Token": token},
            json=resolve_body,
        )
        self.assertEqual(resolved.status_code, 200, resolved.text)
        self.assertEqual(resolved.json()["scene_id"], scene_id)
        self.assertEqual(resolved.json()["asset_path"], "assets/environment/panorama.png")
        self.assertEqual(resolved.json()["rotation_degrees"], 12.0)

        asset = self.client.get(resolved.json()["asset_url"])
        self.assertEqual(asset.status_code, 200, asset.text)
        self.assertEqual(asset.content, b"test-panorama-bytes")

        disabled = self.client.patch(
            f"/api/v1/parcels/bindings/{binding.json()['id']}",
            headers=self.owner_headers(),
            json={"enabled": False},
        )
        self.assertEqual(disabled.status_code, 200, disabled.text)
        revoked = self.client.post(
            "/api/v1/sl/parcels/panorama/resolve",
            headers={"X-InRealm-Parcel-Token": token},
            json=resolve_body,
        )
        self.assertEqual(revoked.status_code, 404, revoked.text)
        revoked_asset = self.client.get(resolved.json()["asset_url"])
        self.assertEqual(revoked_asset.status_code, 404, revoked_asset.text)


if __name__ == "__main__":
    unittest.main()
