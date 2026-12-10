from __future__ import annotations

from datetime import datetime, timedelta, timezone
import hashlib

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from backend.app import storage
from backend.app.database import Base, get_db
from backend.app.main import app
from backend.app.models import (
    AssetGrant,
    GatewayCredential,
    PreviewTicket,
    RegionBinding,
    RevisionAsset,
    Scene,
    SceneRevision,
)
from backend.app.security import hash_token


@pytest.fixture()
def api(tmp_path, monkeypatch):
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    TestingSession = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    Base.metadata.create_all(engine)

    def override_get_db():
        db = TestingSession()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    monkeypatch.setattr(storage, "STORAGE_DIR", tmp_path / "storage")
    client = TestClient(app)
    try:
        yield client, TestingSession
    finally:
        app.dependency_overrides.clear()
        Base.metadata.drop_all(engine)
        engine.dispose()


def _seed_region(TestingSession, *, region_name="Test Region", region_corner="< 256, 512, 0 >"):
    raw_gateway_token = "gateway-test-secret"
    with TestingSession() as db:
        db.add(
            GatewayCredential(
                id="gw_test",
                owner_id="local-owner",
                token_hash=hash_token(raw_gateway_token),
                label="test",
            )
        )
        db.add(
            Scene(
                id="scene_test",
                owner_id="local-owner",
                title="Test Scene",
                status="published",
                current_revision=1,
            )
        )
        db.flush()
        db.add(SceneRevision(scene_id="scene_test", revision_number=1, manifest_json="{}"))
        db.add(
            RegionBinding(
                gateway_id="gw_test",
                scene_id="scene_test",
                region_name=region_name,
                region_corner=region_corner,
                enabled=True,
            )
        )
        db.commit()
    return raw_gateway_token


def test_region_presence_requires_exact_region_name_and_corner(api):
    client, TestingSession = api
    token = _seed_region(TestingSession)

    mismatch = client.post(
        "/api/v1/sl/region-presence",
        headers={"X-InRealm-Gateway": token},
        json={
            "region_name": "Different Region",
            "region_corner": "<256,512,0>",
            "gateway_owner_id": "local-owner",
            "avatar_id": "00000000-0000-0000-0000-000000000001",
        },
    )
    assert mismatch.status_code == 404

    match = client.post(
        "/api/v1/sl/region-presence",
        headers={"X-InRealm-Gateway": token},
        json={
            "region_name": "  TEST   REGION ",
            "region_corner": "<256.00000, 512.00000, 0.00000>",
            "gateway_owner_id": "local-owner",
            "avatar_id": "00000000-0000-0000-0000-000000000001",
        },
    )
    assert match.status_code == 200


def test_preview_ticket_is_single_use(api):
    client, TestingSession = api
    raw_ticket = "preview-ticket-secret"
    with TestingSession() as db:
        db.add(Scene(id="scene_ticket", owner_id="local-owner", title="Ticket Scene", current_revision=1))
        db.flush()
        db.add(SceneRevision(scene_id="scene_ticket", revision_number=1, manifest_json='{"scene":{}}'))
        db.add(
            PreviewTicket(
                id="pt_test",
                ticket_hash=hash_token(raw_ticket),
                scene_id="scene_ticket",
                revision_number=1,
                avatar_id="avatar",
                gateway_id="gw_test",
                expires_at=datetime.now(timezone.utc) + timedelta(minutes=2),
                redeemed=False,
            )
        )
        db.commit()

    first = client.get(f"/api/v1/preview/{raw_ticket}")
    second = client.get(f"/api/v1/preview/{raw_ticket}")
    assert first.status_code == 200
    assert second.status_code == 404


def test_asset_upload_and_delivery_use_content_addressed_file(api):
    client, TestingSession = api
    with TestingSession() as db:
        db.add(Scene(id="scene_upload", owner_id="local-owner", title="Upload Scene"))
        db.commit()

    payload = b"streamed asset payload"
    uploaded = client.put(
        "/api/v1/scenes/scene_upload/assets/models/test.bin",
        headers={"X-API-Key": "dev-owner-key-change-me"},
        files={"file": ("test.bin", payload, "application/octet-stream")},
    )
    assert uploaded.status_code == 200
    metadata = uploaded.json()
    expected_digest = hashlib.sha256(payload).hexdigest()
    assert metadata["sha256"] == expected_digest
    assert metadata["size_bytes"] == len(payload)
    assert storage.get_path(expected_digest).read_bytes() == payload

    raw_grant = "asset-grant-secret"
    with TestingSession() as db:
        revision = SceneRevision(scene_id="scene_upload", revision_number=1, manifest_json="{}")
        db.add(revision)
        db.flush()
        db.add(
            RevisionAsset(
                revision_id=revision.id,
                asset_path="models/test.bin",
                sha256=expected_digest,
                size_bytes=len(payload),
                media_type="application/octet-stream",
            )
        )
        db.add(
            AssetGrant(
                id="ag_test",
                grant_hash=hash_token(raw_grant),
                scene_id="scene_upload",
                revision_number=1,
                asset_path="models/test.bin",
                sha256=expected_digest,
                expires_at=datetime.now(timezone.utc) + timedelta(minutes=2),
            )
        )
        db.commit()

    delivered = client.get(f"/api/v1/delivery/assets/{raw_grant}")
    assert delivered.status_code == 200
    assert delivered.content == payload
    assert delivered.headers["x-asset-sha256"] == expected_digest


def test_cors_does_not_enable_credentials_or_wildcard_origins(api):
    client, _ = api
    response = client.options(
        "/api/health",
        headers={
            "Origin": "https://untrusted.example",
            "Access-Control-Request-Method": "GET",
        },
    )
    assert "access-control-allow-credentials" not in response.headers
    assert response.headers.get("access-control-allow-origin") != "*"



def test_binding_can_be_disabled_updated_and_deleted(api):
    client, TestingSession = api
    token = _seed_region(TestingSession)
    with TestingSession() as db:
        binding = db.query(RegionBinding).one()
        binding_id = binding.id

    headers = {"X-API-Key": "dev-owner-key-change-me"}
    disabled = client.patch(
        f"/api/v1/bindings/{binding_id}",
        headers=headers,
        json={"enabled": False},
    )
    assert disabled.status_code == 200
    assert disabled.json()["enabled"] is False

    presence = client.post(
        "/api/v1/sl/region-presence",
        headers={"X-InRealm-Gateway": token},
        json={
            "region_name": "Test Region",
            "region_corner": "<256,512,0>",
            "gateway_owner_id": "local-owner",
            "avatar_id": "00000000-0000-0000-0000-000000000001",
        },
    )
    assert presence.status_code == 404

    enabled = client.patch(
        f"/api/v1/bindings/{binding_id}",
        headers=headers,
        json={"enabled": True, "region_name": " Updated Region "},
    )
    assert enabled.status_code == 200
    assert enabled.json()["region_name"] == "updated region"

    deleted = client.delete(f"/api/v1/bindings/{binding_id}", headers=headers)
    assert deleted.status_code == 204
    missing = client.patch(
        f"/api/v1/bindings/{binding_id}",
        headers=headers,
        json={"enabled": False},
    )
    assert missing.status_code == 404


def test_duplicate_exact_region_bindings_return_conflict(api):
    client, TestingSession = api
    token = _seed_region(TestingSession)
    with TestingSession() as db:
        db.add(
            RegionBinding(
                gateway_id="gw_test",
                scene_id="scene_test",
                region_name="test region",
                region_corner="<256,512,0>",
                enabled=True,
            )
        )
        db.commit()

    response = client.post(
        "/api/v1/sl/region-presence",
        headers={"X-InRealm-Gateway": token},
        json={
            "region_name": "Test Region",
            "region_corner": "<256,512,0>",
            "gateway_owner_id": "local-owner",
            "avatar_id": "00000000-0000-0000-0000-000000000001",
        },
    )
    assert response.status_code == 409


def test_oversized_upload_is_rejected_and_temp_file_is_removed(api, monkeypatch):
    client, TestingSession = api
    with TestingSession() as db:
        db.add(Scene(id="scene_limit", owner_id="local-owner", title="Limit Scene"))
        db.commit()

    original_put_stream = storage.put_stream
    monkeypatch.setattr(
        storage,
        "put_stream",
        lambda source: original_put_stream(source, max_bytes=4),
    )
    response = client.put(
        "/api/v1/scenes/scene_limit/assets/models/large.bin",
        headers={"X-API-Key": "dev-owner-key-change-me"},
        files={"file": ("large.bin", b"12345", "application/octet-stream")},
    )
    assert response.status_code == 413
    assert not list((storage.STORAGE_DIR).glob(".upload-*"))
