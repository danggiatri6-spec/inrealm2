"""Public preview bootstrap and asset delivery grants."""
from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from sqlalchemy import update
from sqlalchemy.orm import Session

from .. import storage
from ..config import ASSET_GRANT_TTL
from ..database import get_db
from ..models import AssetGrant, PreviewTicket, RevisionAsset, Scene, SceneRevision
from ..schemas import PreviewBootstrap
from ..security import hash_token, new_opaque_id

router = APIRouter(tags=["preview"])


def _resolve_ticket(raw_ticket: str, db: Session) -> PreviewTicket:
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    redeemed = db.execute(
        update(PreviewTicket)
        .where(
            PreviewTicket.ticket_hash == hash_token(raw_ticket),
            PreviewTicket.redeemed.is_(False),
            PreviewTicket.expires_at >= now,
        )
        .values(redeemed=True)
        .execution_options(synchronize_session=False)
    )
    if redeemed.rowcount != 1:
        raise HTTPException(status_code=404, detail="Invalid, expired, or already redeemed ticket")
    ticket = (
        db.query(PreviewTicket)
        .filter(PreviewTicket.ticket_hash == hash_token(raw_ticket))
        .one_or_none()
    )
    if not ticket:
        raise HTTPException(status_code=404, detail="Invalid or expired ticket")
    return ticket


@router.get("/api/v1/preview/{ticket}", response_model=PreviewBootstrap)
def preview_bootstrap(ticket: str, db: Session = Depends(get_db)) -> PreviewBootstrap:
    pt = _resolve_ticket(ticket, db)
    scene = db.query(Scene).filter(Scene.id == pt.scene_id).one_or_none()
    if not scene:
        raise HTTPException(status_code=404, detail="Scene not found")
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

    links = db.query(RevisionAsset).filter(RevisionAsset.revision_id == rev.id).all()
    assets: list[dict[str, str]] = []
    for link in links:
        raw_grant = new_opaque_id("gr_", 20)
        grant = AssetGrant(
            id=new_opaque_id("ag_"),
            grant_hash=hash_token(raw_grant),
            scene_id=pt.scene_id,
            revision_number=pt.revision_number,
            asset_path=link.asset_path,
            sha256=link.sha256,
            expires_at=datetime.now(timezone.utc) + timedelta(seconds=ASSET_GRANT_TTL),
        )
        db.add(grant)
        assets.append(
            {
                "path": link.asset_path,
                "sha256": link.sha256,
                "url": f"/api/v1/delivery/assets/{raw_grant}",
                "media_type": link.media_type,
            }
        )
    db.commit()

    return PreviewBootstrap(
        scene_id=scene.id,
        revision_number=pt.revision_number,
        title=scene.title,
        manifest=json.loads(rev.manifest_json),
        assets=assets,
    )


@router.get("/api/v1/delivery/assets/{grant}")
def deliver_asset(grant: str, db: Session = Depends(get_db)) -> FileResponse:
    row = db.query(AssetGrant).filter(AssetGrant.grant_hash == hash_token(grant)).one_or_none()
    if not row:
        raise HTTPException(status_code=404, detail="Invalid grant")
    now = datetime.now(timezone.utc)
    exp = row.expires_at
    if exp.tzinfo is None:
        exp = exp.replace(tzinfo=timezone.utc)
    if exp < now:
        raise HTTPException(status_code=404, detail="Grant expired")
    path = storage.get_path(row.sha256)
    if path is None:
        raise HTTPException(status_code=404, detail="Asset missing")

    media = "application/octet-stream"
    link = (
        db.query(RevisionAsset)
        .join(SceneRevision)
        .filter(
            SceneRevision.scene_id == row.scene_id,
            SceneRevision.revision_number == row.revision_number,
            RevisionAsset.asset_path == row.asset_path,
            RevisionAsset.sha256 == row.sha256,
        )
        .first()
    )
    if link and link.media_type:
        media = link.media_type

    return FileResponse(
        path=path,
        media_type=media,
        headers={
            "Cache-Control": "private, max-age=60",
            "X-Asset-Path": row.asset_path,
            "X-Asset-SHA256": row.sha256,
        },
    )
