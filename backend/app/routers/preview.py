"""Public preview bootstrap and asset delivery grants."""
from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from sqlalchemy import update
from sqlalchemy.orm import Session

from .. import storage
from ..config import ASSET_GRANT_TTL
from ..database import get_db
from ..models import (\n    AssetGrant, ParcelAssetGrantBinding, ParcelBinding, ParcelViewerCredential,\n    PreviewTicket, RevisionAsset, Scene, SceneRevision,\n)
from ..schemas import PreviewBootstrap
from ..security import hash_token, new_opaque_id

router = APIRouter(tags=["preview"])


def _resolve_ticket(raw_ticket: str, db: Session) -> PreviewTicket:
    ticket = (
        db.query(PreviewTicket)
        .filter(PreviewTicket.ticket_hash == hash_token(raw_ticket))
        .one_or_none()
    )
    if not ticket:
        raise HTTPException(status_code=404, detail="Invalid or expired ticket")
    now = datetime.now(timezone.utc)
    exp = ticket.expires_at
    if exp.tzinfo is None:
        exp = exp.replace(tzinfo=timezone.utc)
    if exp < now:
        raise HTTPException(status_code=404, detail="Ticket expired")
    if ticket.redeemed:
        raise HTTPException(status_code=404, detail="Ticket already redeemed")
    return ticket


@router.get("/api/v1/preview/{ticket}", response_model=PreviewBootstrap)
def preview_bootstrap(ticket: str, db: Session = Depends(get_db)) -> PreviewBootstrap:
    pt = _resolve_ticket(ticket, db)
    scene = db.query(Scene).filter(Scene.id == pt.scene_id).one_or_none()
    if not scene or scene.status != "published":
        raise HTTPException(status_code=404, detail="Scene is no longer published")
    rev = (
        db.query(SceneRevision)
        .filter(
            SceneRevision.scene_id == pt.scene_id,
            SceneRevision.revision_number == pt.revision_number,
        )
        .one_or_none()
    )
    if not rev:
        raise HTTPException(status_code=404, detail="Revision not found")

    # Atomic claim: only one concurrent request can redeem this ticket.
    claimed = db.execute(
        update(PreviewTicket)
        .where(PreviewTicket.id == pt.id, PreviewTicket.redeemed.is_(False))
        .values(redeemed=True)
    )
    if claimed.rowcount != 1:
        db.rollback()
        raise HTTPException(status_code=404, detail="Ticket already redeemed")

    links = db.query(RevisionAsset).filter(RevisionAsset.revision_id == rev.id).all()
    assets: list[dict[str, str]] = []
    for link in links:
        raw_grant = new_opaque_id("gr_", 20)
        db.add(
            AssetGrant(
                id=new_opaque_id("ag_"),
                grant_hash=hash_token(raw_grant),
                scene_id=pt.scene_id,
                revision_number=pt.revision_number,
                asset_path=link.asset_path,
                sha256=link.sha256,
                expires_at=datetime.now(timezone.utc) + timedelta(seconds=ASSET_GRANT_TTL),
            )
        )
        assets.append({
            "path": link.asset_path,
            "sha256": link.sha256,
            "url": f"/api/v1/delivery/assets/{raw_grant}",
            "media_type": link.media_type,
        })
    db.commit()

    return PreviewBootstrap(
        scene_id=scene.id,
        revision_number=pt.revision_number,
        title=scene.title,
        manifest=json.loads(rev.manifest_json),
        assets=assets,
    )


@router.get("/api/v1/delivery/assets/{grant}")
def deliver_asset(grant: str, db: Session = Depends(get_db)) -> Response:
    row = db.query(AssetGrant).filter(AssetGrant.grant_hash == hash_token(grant)).one_or_none()
    if not row:
        raise HTTPException(status_code=404, detail="Invalid grant")
    now = datetime.now(timezone.utc)
    exp = row.expires_at
    if exp.tzinfo is None:
        exp = exp.replace(tzinfo=timezone.utc)
    if exp < now:
        raise HTTPException(status_code=404, detail="Grant expired")

    parcel_scope = (
        db.query(ParcelAssetGrantBinding)
        .filter(ParcelAssetGrantBinding.grant_id == row.id)
        .one_or_none()
    )
    if parcel_scope:
        binding = db.query(ParcelBinding).filter(ParcelBinding.id == parcel_scope.binding_id).one_or_none()
        credential = (
            db.query(ParcelViewerCredential)
            .filter(ParcelViewerCredential.id == parcel_scope.credential_id)
            .one_or_none()
        )
        if not binding or not binding.enabled or not credential or credential.revoked:
            raise HTTPException(status_code=404, detail="Parcel access has been revoked")
        if credential.expires_at:
            credential_expiry = credential.expires_at
            if credential_expiry.tzinfo is None:
                credential_expiry = credential_expiry.replace(tzinfo=timezone.utc)
            if credential_expiry <= now:
                raise HTTPException(status_code=404, detail="Parcel access credential expired")

    scene = db.query(Scene).filter(Scene.id == row.scene_id).one_or_none()
    if not scene or scene.status != "published":
        raise HTTPException(status_code=404, detail="Scene is no longer published")
    revision = (
        db.query(SceneRevision)
        .filter(
            SceneRevision.scene_id == row.scene_id,
            SceneRevision.revision_number == row.revision_number,
        )
        .one_or_none()
    )
    if not revision:
        raise HTTPException(status_code=404, detail="Revision not found")
    link = (
        db.query(RevisionAsset)
        .filter(
            RevisionAsset.revision_id == revision.id,
            RevisionAsset.asset_path == row.asset_path,
            RevisionAsset.sha256 == row.sha256,
        )
        .one_or_none()
    )
    if not link:
        raise HTTPException(status_code=404, detail="Asset is not part of this revision")
    data = storage.get_bytes(row.sha256)
    if data is None:
        raise HTTPException(status_code=404, detail="Asset missing")

    return Response(
        content=data,
        media_type=link.media_type or "application/octet-stream",
        headers={
            "Cache-Control": "private, max-age=60",
            "X-Asset-Path": row.asset_path,
            "X-Asset-SHA256": row.sha256,
        },
    )
