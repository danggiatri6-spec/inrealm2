"""Owner-managed exact SL parcel to Scene bindings."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import ParcelBinding, Scene
from ..schemas import ParcelBindingCreate, ParcelBindingOut, ParcelBindingUpdate
from ..security import require_owner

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
    db.commit()
    db.refresh(row)
    return _out(row)
