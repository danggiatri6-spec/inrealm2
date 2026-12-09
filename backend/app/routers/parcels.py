"""Owner-managed exact SL parcel to Scene bindings."""
from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, Header, HTTPException
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..config import ASSET_GRANT_TTL
from ..database import get_db
from ..models import AssetGrant, ParcelAssetGrantBinding, ParcelBinding, ParcelViewerCredential, RevisionAsset, Scene, SceneRevision
from ..schemas import (
    ParcelBindingCreate, ParcelBindingOut, ParcelBindingUpdate,
    ParcelPanoramaResolveRequest, ParcelPanoramaResolveResponse, ParcelViewerCredentialOut,
)
from ..security import hash_token, new_opaque_id, require_owner

router = APIRouter(prefix="/api/v1/parcels/bindings", tags=["parcel-bindings"])


def _out(row: ParcelBinding) -> ParcelBindingOut:
    return ParcelBindingOut(
        id=row.id,
        grid_id=row.grid_id,
        region_id=row.region_id,
        region_handle=row.region_handle,
        parcel_id=row.parcel_id,
        parcel_local_id=row.parcel_local_id,
        scene_id=row.scene_id,
        enabled=row.enabled,
        created_at=row.created_at,
    )


@router.post("", response_model=ParcelBindingOut, status_code=201)
def create_parcel_binding(
    body: ParcelBindingCreate,
    owner_id: str = Depends(require_owner),
    db: Session = Depends(get_db),
) -> ParcelBindingOut:
    scene = (
        db.query(Scene)
        .filter(Scene.id == body.scene_id, Scene.owner_id == owner_id)
        .one_or_none()
    )
    if not scene:
        raise HTTPException(status_code=404, detail="Scene not found")

    region_handle = body.region_handle.strip().lower().removeprefix("0x")
    if not region_handle or len(region_handle) > 16 or any(c not in "0123456789abcdef" for c in region_handle):
        raise HTTPException(status_code=422, detail="region_handle must be a hexadecimal U64 value")
    identity = {
        "grid_id": body.grid_id.strip(),
        "region_id": body.region_id.strip().lower(),
        "region_handle": region_handle,
        "parcel_id": body.parcel_id.strip().lower(),
        "parcel_local_id": body.parcel_local_id,
    }
    existing = (
        db.query(ParcelBinding)
        .filter_by(**identity)
        .one_or_none()
    )
    if existing:
        if existing.owner_id != owner_id:
            raise HTTPException(status_code=409, detail="Parcel identity is already bound")
        if existing.enabled:
            raise HTTPException(status_code=409, detail="Parcel already has an enabled Scene binding")
        existing.scene_id = scene.id
        existing.enabled = True
        db.commit()
        db.refresh(existing)
        return _out(existing)

    row = ParcelBinding(owner_id=owner_id, scene_id=scene.id, enabled=True, **identity)
    db.add(row)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="Parcel binding conflicts with an existing mapping") from exc
    db.refresh(row)
    return _out(row)


@router.get("", response_model=list[ParcelBindingOut])
def list_parcel_bindings(
    owner_id: str = Depends(require_owner),
    db: Session = Depends(get_db),
) -> list[ParcelBindingOut]:
    rows = (
        db.query(ParcelBinding)
        .filter(ParcelBinding.owner_id == owner_id)
        .order_by(ParcelBinding.id.desc())
        .all()
    )
    return [_out(row) for row in rows]


@router.patch("/{binding_id}", response_model=ParcelBindingOut)
def update_parcel_binding(
    binding_id: int,
    body: ParcelBindingUpdate,
    owner_id: str = Depends(require_owner),
    db: Session = Depends(get_db),
) -> ParcelBindingOut:
    row = (
        db.query(ParcelBinding)
        .filter(ParcelBinding.id == binding_id, ParcelBinding.owner_id == owner_id)
        .one_or_none()
    )
    if not row:
        raise HTTPException(status_code=404, detail="Parcel binding not found")
    row.enabled = body.enabled
    if not body.enabled:
        for credential in db.query(ParcelViewerCredential).filter(
            ParcelViewerCredential.binding_id == row.id,
            ParcelViewerCredential.revoked.is_(False),
        ):
            credential.revoked = True
    db.commit()
    db.refresh(row)
    return _out(row)


@router.post("/{binding_id}/viewer-credential", response_model=ParcelViewerCredentialOut)
def rotate_viewer_credential(
    binding_id: int,
    owner_id: str = Depends(require_owner),
    db: Session = Depends(get_db),
) -> ParcelViewerCredentialOut:
    binding = (
        db.query(ParcelBinding)
        .filter(ParcelBinding.id == binding_id, ParcelBinding.owner_id == owner_id)
        .one_or_none()
    )
    if not binding or not binding.enabled:
        raise HTTPException(status_code=404, detail="Enabled parcel binding not found")
    for old in db.query(ParcelViewerCredential).filter(
        ParcelViewerCredential.binding_id == binding.id,
        ParcelViewerCredential.revoked.is_(False),
    ):
        old.revoked = True
    raw = new_opaque_id("pvc_", 32)
    expires = datetime.now(timezone.utc) + timedelta(days=90)
    db.add(ParcelViewerCredential(
        binding_id=binding.id,
        token_hash=hash_token(raw),
        revoked=False,
        expires_at=expires,
    ))
    db.commit()
    return ParcelViewerCredentialOut(binding_id=binding.id, token=raw, expires_at=expires)


panorama_router = APIRouter(prefix="/api/v1/sl/parcels", tags=["parcel-panorama"])


@panorama_router.post("/panorama/resolve", response_model=ParcelPanoramaResolveResponse)
def resolve_parcel_panorama(
    body: ParcelPanoramaResolveRequest,
    x_inrealm_parcel_token: str | None = Header(default=None, alias="X-InRealm-Parcel-Token"),
    db: Session = Depends(get_db),
) -> ParcelPanoramaResolveResponse:
    if not x_inrealm_parcel_token:
        raise HTTPException(status_code=401, detail="Missing parcel Viewer credential")

    region_handle = body.region_handle.strip().lower().removeprefix("0x")
    identity = {
        "grid_id": body.grid_id.strip(),
        "region_id": body.region_id.strip().lower(),
        "region_handle": region_handle,
        "parcel_id": body.parcel_id.strip().lower(),
        "parcel_local_id": body.parcel_local_id,
        "enabled": True,
    }
    binding = db.query(ParcelBinding).filter_by(**identity).one_or_none()
    if not binding:
        raise HTTPException(status_code=404, detail="No active Scene binding for this parcel")

    credential = (
        db.query(ParcelViewerCredential)
        .filter(
            ParcelViewerCredential.binding_id == binding.id,
            ParcelViewerCredential.token_hash == hash_token(x_inrealm_parcel_token),
            ParcelViewerCredential.revoked.is_(False),
        )
        .one_or_none()
    )
    if not credential:
        raise HTTPException(status_code=401, detail="Invalid or revoked parcel Viewer credential")
    now = datetime.now(timezone.utc)
    if credential.expires_at:
        expires = credential.expires_at
        if expires.tzinfo is None:
            expires = expires.replace(tzinfo=timezone.utc)
        if expires <= now:
            raise HTTPException(status_code=401, detail="Parcel Viewer credential expired")

    scene = db.query(Scene).filter(Scene.id == binding.scene_id).one_or_none()
    if not scene or scene.status != "published" or scene.current_revision < 1:
        raise HTTPException(status_code=404, detail="Bound Scene is not published")
    revision = (
        db.query(SceneRevision)
        .filter(
            SceneRevision.scene_id == scene.id,
            SceneRevision.revision_number == scene.current_revision,
        )
        .one_or_none()
    )
    if not revision:
        raise HTTPException(status_code=404, detail="Published Scene revision is missing")

    manifest = json.loads(revision.manifest_json)
    environment = (manifest.get("content") or {}).get("environment") or {}
    if environment.get("type") != "equirectangular":
        raise HTTPException(status_code=422, detail="Published Scene has no supported equirectangular panorama")
    asset_path = environment.get("image")
    if not isinstance(asset_path, str) or not asset_path:
        raise HTTPException(status_code=422, detail="Panorama asset path is missing")
    link = (
        db.query(RevisionAsset)
        .filter(RevisionAsset.revision_id == revision.id, RevisionAsset.asset_path == asset_path)
        .one_or_none()
    )
    if not link:
        raise HTTPException(status_code=404, detail="Panorama asset is not part of the published revision")

    raw_grant = new_opaque_id("gr_", 24)
    grant_expires = now + timedelta(seconds=ASSET_GRANT_TTL)
    grant_id = new_opaque_id("ag_")
    db.add(AssetGrant(
        id=grant_id,
        grant_hash=hash_token(raw_grant),
        scene_id=scene.id,
        revision_number=revision.revision_number,
        asset_path=link.asset_path,
        sha256=link.sha256,
        expires_at=grant_expires,
    ))
    db.add(ParcelAssetGrantBinding(
        grant_id=grant_id,
        binding_id=binding.id,
        credential_id=credential.id,
    ))
    db.commit()

    return ParcelPanoramaResolveResponse(
        scene_id=scene.id,
        revision_number=revision.revision_number,
        title=scene.title,
        asset_path=link.asset_path,
        sha256=link.sha256,
        size_bytes=link.size_bytes,
        media_type=link.media_type,
        rotation_degrees=float(environment.get("rotationDegrees", 0.0)),
        exposure=float(environment.get("exposure", 1.0)),
        asset_url=f"/api/v1/delivery/assets/{raw_grant}",
        grant_expires_at=grant_expires,
    )
