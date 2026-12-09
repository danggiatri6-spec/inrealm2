"""InRealm2 API v1 reference backend (FastAPI + SQLite)."""
from __future__ import annotations

import hashlib
import json
import mimetypes
import os
import secrets
import shutil
import tempfile
import sqlite3
import uuid
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from fastapi import Depends, FastAPI, Header, HTTPException, Request, Response
from fastapi.responses import FileResponse, JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from packages.scene_pack.inrealm_scene_pack import ScenePackError, import_pack as import_scene_pack, validate_manifest as validate_scene_pack_manifest


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def iso(value: datetime) -> str:
    return value.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def digest(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def new_id(prefix: str) -> str:
    return prefix + "_" + uuid.uuid4().hex


class SceneCreate(BaseModel):
    title: str = Field(min_length=1, max_length=160)
    description: str = Field(default="", max_length=4000)
    visibility: str = Field(default="private", pattern="^(private|unlisted|public)$")


class ScenePatch(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=160)
    description: str | None = Field(default=None, max_length=4000)
    visibility: str | None = Field(default=None, pattern="^(private|unlisted|public)$")
    status: str | None = Field(default=None, pattern="^(draft|published|archived)$")


class RevisionCreate(BaseModel):
    manifest: dict[str, Any]


class DuplicateScene(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=160)


class GatewayCreate(BaseModel):
    sl_owner_id: str


class GatewayBinding(BaseModel):
    scene_id: str
    region_name: str = Field(min_length=1, max_length=128)
    region_corner: str = Field(min_length=1, max_length=128)
    enabled: bool = True


class PresenceRequest(BaseModel):
    region_name: str = Field(min_length=1, max_length=128)
    region_corner: str = Field(min_length=1, max_length=128)
    gateway_owner_id: str
    avatar_id: str

class ParcelPanoramaBinding(BaseModel):
    scene_id: str = Field(min_length=1, max_length=128)
    grid_id: str = Field(min_length=1, max_length=32, pattern="^[a-z0-9][a-z0-9._-]{0,31}$")
    region_id: str
    region_handle: int = Field(ge=0)
    parcel_id: str
    active: bool = True


class ParcelPanoramaResolve(BaseModel):
    grid_id: str
    region_id: str
    region_handle: int = Field(ge=0)
    parcel_id: str


def validate_manifest(manifest: Any, expected_scene_id: str | None = None) -> None:
    """Apply the canonical Scene Pack v1 schema/path validation to API revisions."""
    try:
        validate_scene_pack_manifest(manifest)
    except ScenePackError as exc:
        raise HTTPException(422, detail={"code": "invalid_manifest", "message": str(exc)}) from exc
    if expected_scene_id and manifest["scene"]["id"] != expected_scene_id:
        raise HTTPException(422, detail={"code": "scene_id_mismatch", "message": "Manifest scene.id must match the Scene record"})


def create_app(database_path: str | Path | None = None) -> FastAPI:
    db_path = str(database_path or os.getenv("INREALM_DATABASE", "inrealm.sqlite3"))

    def connect() -> sqlite3.Connection:
        connection = sqlite3.connect(db_path, timeout=10)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        return connection

    @contextmanager
    def db_session():
        connection = connect()
        try:
            yield connection
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def initialize() -> None:
        Path(db_path).parent.mkdir(parents=True, exist_ok=True)
        with db_session() as db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS scenes (
                id TEXT PRIMARY KEY,
                owner_id TEXT NOT NULL,
                title TEXT NOT NULL,
                description TEXT NOT NULL DEFAULT '',
                visibility TEXT NOT NULL CHECK (visibility IN ('private','unlisted','public')),
                status TEXT NOT NULL CHECK (status IN ('draft','published','archived')),
                revision INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS scene_revisions (
                id TEXT PRIMARY KEY,
                scene_id TEXT NOT NULL REFERENCES scenes(id) ON DELETE CASCADE,
                revision_number INTEGER NOT NULL,
                manifest_json TEXT NOT NULL,
                created_at TEXT NOT NULL,
                UNIQUE(scene_id, revision_number)
            );
            CREATE TABLE IF NOT EXISTS gateways (
                id TEXT PRIMARY KEY,
                owner_id TEXT NOT NULL,
                token_hash TEXT NOT NULL UNIQUE,
                sl_owner_id TEXT NOT NULL,
                created_at TEXT NOT NULL,
                rotated_at TEXT,
                revoked_at TEXT
            );
            CREATE TABLE IF NOT EXISTS region_bindings (
                gateway_id TEXT PRIMARY KEY REFERENCES gateways(id) ON DELETE CASCADE,
                scene_id TEXT NOT NULL REFERENCES scenes(id) ON DELETE CASCADE,
                region_name TEXT NOT NULL,
                region_corner TEXT NOT NULL,
                enabled INTEGER NOT NULL DEFAULT 1
            );
            CREATE TABLE IF NOT EXISTS preview_tickets (
                token_hash TEXT PRIMARY KEY,
                scene_id TEXT NOT NULL REFERENCES scenes(id) ON DELETE CASCADE,
                revision_number INTEGER NOT NULL,
                visitor_id TEXT NOT NULL,
                gateway_id TEXT NOT NULL REFERENCES gateways(id) ON DELETE CASCADE,
                region_name TEXT NOT NULL,
                region_corner TEXT NOT NULL,
                expires_at TEXT NOT NULL,
                created_at TEXT NOT NULL
            );
            CREATE INDEX IF NOT EXISTS idx_tickets_rate ON preview_tickets(gateway_id, visitor_id, created_at);
            CREATE TABLE IF NOT EXISTS parcel_panorama_bindings (
                id TEXT PRIMARY KEY,
                owner_id TEXT NOT NULL,
                scene_id TEXT NOT NULL REFERENCES scenes(id) ON DELETE CASCADE,
                grid_id TEXT NOT NULL,
                region_id TEXT NOT NULL,
                region_handle INTEGER NOT NULL CHECK (region_handle >= 0),
                parcel_id TEXT NOT NULL,
                revision INTEGER NOT NULL DEFAULT 1 CHECK (revision > 0),
                active INTEGER NOT NULL DEFAULT 1,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                UNIQUE(grid_id, region_id, region_handle, parcel_id)
            );
            CREATE INDEX IF NOT EXISTS idx_parcel_panorama_scene ON parcel_panorama_bindings(scene_id, active);
            CREATE TABLE IF NOT EXISTS viewer_asset_grants (
                token_hash TEXT PRIMARY KEY,
                binding_id TEXT NOT NULL REFERENCES parcel_panorama_bindings(id) ON DELETE CASCADE,
                binding_revision INTEGER NOT NULL,
                scene_id TEXT NOT NULL REFERENCES scenes(id) ON DELETE CASCADE,
                revision_number INTEGER NOT NULL,
                owner_id TEXT,
                expires_at TEXT NOT NULL,
                created_at TEXT NOT NULL
            );
            CREATE INDEX IF NOT EXISTS idx_viewer_asset_grants_binding ON viewer_asset_grants(binding_id, expires_at);
            """)
    initialize()
    # Additive migration for databases created by the early prototype.
    with db_session() as db:
        gateway_columns = {row["name"] for row in db.execute("PRAGMA table_info(gateways)").fetchall()}
        if "sl_owner_id" not in gateway_columns:
            db.execute("ALTER TABLE gateways ADD COLUMN sl_owner_id TEXT")
        if "rotated_at" not in gateway_columns:
            db.execute("ALTER TABLE gateways ADD COLUMN rotated_at TEXT")
        ticket_columns = {row["name"] for row in db.execute("PRAGMA table_info(preview_tickets)").fetchall()}
        if "region_corner" not in ticket_columns:
            db.execute("ALTER TABLE preview_tickets ADD COLUMN region_corner TEXT")
    app = FastAPI(title="InRealm2 API", version="1.0.0")
    origins = [origin.strip() for origin in os.getenv("INREALM_CORS_ORIGINS", "http://localhost:5173").split(",") if origin.strip()]
    app.add_middleware(
        CORSMiddleware,
        allow_origins=origins,
        allow_methods=["GET", "POST", "PATCH", "PUT", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type", "X-InRealm-Gateway"],
        allow_credentials=False,
    )
    app.state.db_path = db_path

    from fastapi.exceptions import RequestValidationError

    @app.exception_handler(RequestValidationError)
    async def validation_error_handler(request: Request, exc: RequestValidationError):
        return JSONResponse(status_code=422, content={"error": {
            "code": "invalid_request",
            "message": "Request validation failed",
            "requestId": getattr(request.state, "request_id", "req_unknown"),
        }})

    @app.exception_handler(HTTPException)
    async def http_error_handler(request: Request, exc: HTTPException):
        detail = exc.detail
        if isinstance(detail, dict) and "code" in detail:
            error = detail
        else:
            error = {"code": "request_failed", "message": str(detail)}
        return JSONResponse(status_code=exc.status_code, content={"error": {
            "code": error["code"],
            "message": error.get("message", "The request could not be processed"),
            "requestId": getattr(request.state, "request_id", "req_unknown"),
        }})

    @app.middleware("http")
    async def request_id_middleware(request: Request, call_next):
        request.state.request_id = "req_" + uuid.uuid4().hex[:16]
        response = await call_next(request)
        response.headers["X-Request-ID"] = request.state.request_id
        return response

    def get_user(authorization: str | None = Header(default=None)) -> str:
        if not authorization or not authorization.startswith("Bearer "):
            raise HTTPException(401, detail={"code": "unauthorized", "message": "Bearer authentication is required"})
        token = authorization[7:].strip()
        try:
            mapping = json.loads(os.getenv("INREALM_USER_TOKENS", "{}"))
        except json.JSONDecodeError:
            raise HTTPException(500, detail={"code": "server_configuration_error", "message": "User token configuration is invalid"})
        user_id = mapping.get(token) if isinstance(mapping, dict) else None
        if not isinstance(user_id, str) or not user_id:
            raise HTTPException(401, detail={"code": "unauthorized", "message": "Invalid bearer token"})
        return user_id

    def get_optional_user(authorization: str | None = Header(default=None)) -> str | None:
        """Authenticate when credentials are supplied; allow anonymous public previews."""
        if not authorization:
            return None
        if not authorization.startswith("Bearer "):
            raise HTTPException(401, detail={"code": "unauthorized", "message": "Invalid bearer authentication"})
        token = authorization[7:].strip()
        try:
            mapping = json.loads(os.getenv("INREALM_USER_TOKENS", "{}"))
        except json.JSONDecodeError:
            raise HTTPException(500, detail={"code": "server_configuration_error", "message": "User token configuration is invalid"})
        user_id = mapping.get(token) if isinstance(mapping, dict) else None
        if not isinstance(user_id, str) or not user_id:
            raise HTTPException(401, detail={"code": "unauthorized", "message": "Invalid bearer token"})
        return user_id

    def get_gateway(x_inrealm_gateway: str | None = Header(default=None, alias="X-InRealm-Gateway")) -> sqlite3.Row:
        if not x_inrealm_gateway:
            raise HTTPException(401, detail={"code": "invalid_gateway", "message": "Gateway credential is required"})
        with db_session() as db:
            row = db.execute("SELECT * FROM gateways WHERE token_hash = ? AND revoked_at IS NULL", (digest(x_inrealm_gateway),)).fetchone()
        if row is None:
            raise HTTPException(401, detail={"code": "invalid_gateway", "message": "Gateway credential is invalid or revoked"})
        return row

    def owned_scene(db: sqlite3.Connection, scene_id: str, owner_id: str) -> sqlite3.Row:
        row = db.execute("SELECT * FROM scenes WHERE id = ? AND owner_id = ?", (scene_id, owner_id)).fetchone()
        if row is None:
            raise HTTPException(404, detail={"code": "not_found", "message": "Scene not found"})
        return row

    @app.get("/health")
    def health():
        return {"status": "ok", "service": "inrealm2-api", "apiVersion": "v1"}

    @app.post("/api/v1/scenes", status_code=201)
    def create_scene(body: SceneCreate, owner_id: str = Depends(get_user)):
        now = iso(utcnow())
        scene_id = new_id("scene")
        with db_session() as db:
            db.execute(
                "INSERT INTO scenes(id,owner_id,title,description,visibility,status,revision,created_at,updated_at) VALUES(?,?,?,?,?,'draft',0,?,?)",
                (scene_id, owner_id, body.title, body.description, body.visibility, now, now),
            )
        return {"id": scene_id, "title": body.title, "description": body.description,
                "visibility": body.visibility, "status": "draft", "revision": 0, "createdAt": now, "updatedAt": now}

    @app.get("/api/v1/scenes")
    def list_scenes(owner_id: str = Depends(get_user)):
        with db_session() as db:
            rows = db.execute("SELECT * FROM scenes WHERE owner_id = ? ORDER BY updated_at DESC", (owner_id,)).fetchall()
        return {"items": [dict(row) for row in rows]}

    @app.get("/api/v1/scenes/{scene_id}")
    def get_scene(scene_id: str, owner_id: str = Depends(get_user)):
        with db_session() as db:
            row = owned_scene(db, scene_id, owner_id)
            revision = db.execute("SELECT manifest_json,created_at FROM scene_revisions WHERE scene_id=? AND revision_number=?",
                                  (scene_id, row["revision"])).fetchone() if row["revision"] else None
        result = dict(row)
        result["currentManifest"] = json.loads(revision["manifest_json"]) if revision else None
        return result

    @app.patch("/api/v1/scenes/{scene_id}")
    def patch_scene(scene_id: str, body: ScenePatch, owner_id: str = Depends(get_user)):
        changes = {key: value for key, value in body.model_dump(exclude_unset=True).items() if value is not None}
        if not changes:
            raise HTTPException(400, detail={"code": "empty_patch", "message": "No fields supplied"})
        with db_session() as db:
            row = owned_scene(db, scene_id, owner_id)
            if changes.get("status") == "published" and row["revision"] == 0:
                raise HTTPException(409, detail={"code": "revision_required", "message": "A Scene needs a saved revision before publishing"})
            assignments = ", ".join(f"{key} = ?" for key in changes)
            values = list(changes.values()) + [iso(utcnow()), scene_id, owner_id]
            db.execute(f"UPDATE scenes SET {assignments}, updated_at = ? WHERE id = ? AND owner_id = ?", values)
            updated = owned_scene(db, scene_id, owner_id)
        return dict(updated)


    @app.post("/api/v1/scenes/{scene_id}/revisions/{revision_number}/pack", status_code=201)
    async def upload_scene_pack(scene_id: str, revision_number: int, request: Request,
                                owner_id: str = Depends(get_user)):
        """Attach a validated immutable Scene Pack archive to an existing revision."""
        content_type = request.headers.get("content-type", "").split(";", 1)[0].strip().lower()
        if content_type not in ("application/zip", "application/vnd.inrealm.scene-pack+zip"):
            raise HTTPException(415, detail={"code": "unsupported_media_type", "message": "Upload a ZIP Scene Pack"})
        asset_root = Path(os.getenv("INREALM_ASSET_ROOT", str(Path(db_path).resolve().parent / "scene-assets"))).resolve()
        asset_root.mkdir(parents=True, exist_ok=True)
        target = (asset_root / scene_id / str(revision_number)).resolve()
        if asset_root not in target.parents:
            raise HTTPException(400, detail={"code": "invalid_scene_path", "message": "Invalid Scene revision path"})
        with db_session() as db:
            scene = db.execute("SELECT id FROM scenes WHERE id=? AND owner_id=?", (scene_id, owner_id)).fetchone()
            revision = db.execute("SELECT manifest_json FROM scene_revisions WHERE scene_id=? AND revision_number=?",
                                  (scene_id, revision_number)).fetchone()
        if scene is None or revision is None:
            raise HTTPException(404, detail={"code": "not_found", "message": "Scene revision not found"})
        if target.exists():
            raise HTTPException(409, detail={"code": "pack_already_uploaded", "message": "Scene revision assets are immutable once uploaded"})
        max_upload = 256 * 1024 * 1024
        declared_length = request.headers.get("content-length")
        if declared_length:
            try:
                if int(declared_length) > max_upload:
                    raise HTTPException(413, detail={"code": "pack_too_large", "message": "Scene Pack exceeds 256 MiB"})
            except ValueError:
                raise HTTPException(400, detail={"code": "invalid_content_length", "message": "Invalid Content-Length"})
        with tempfile.TemporaryDirectory(dir=str(asset_root.parent)) as temporary:
            temporary_path = Path(temporary)
            archive_path = temporary_path / "upload.inrealm"
            size = 0
            with archive_path.open("wb") as output:
                async for chunk in request.stream():
                    size += len(chunk)
                    if size > max_upload:
                        raise HTTPException(413, detail={"code": "pack_too_large", "message": "Scene Pack exceeds 256 MiB"})
                    output.write(chunk)
            extracted = temporary_path / "extracted"
            try:
                imported_manifest = import_scene_pack(archive_path, extracted)
            except ScenePackError as exc:
                raise HTTPException(422, detail={"code": "invalid_scene_pack", "message": str(exc)}) from exc
            expected_manifest = json.loads(revision["manifest_json"])
            if imported_manifest != expected_manifest:
                raise HTTPException(422, detail={"code": "revision_manifest_mismatch", "message": "Uploaded pack manifest must exactly match the saved revision"})
            target.parent.mkdir(parents=True, exist_ok=True)
            try:
                os.replace(extracted, target)
            except FileExistsError:
                raise HTTPException(409, detail={"code": "pack_already_uploaded", "message": "Scene revision assets are immutable once uploaded"})
        refs = validate_scene_pack_manifest(imported_manifest)
        return {"sceneId": scene_id, "revision": revision_number, "assetCount": len(refs),
                "status": "stored", "immutable": True}

    @app.post("/api/v1/scenes/{scene_id}/revisions", status_code=201)
    def save_revision(scene_id: str, body: RevisionCreate, owner_id: str = Depends(get_user)):
        with db_session() as db:
            scene = owned_scene(db, scene_id, owner_id)
            validate_manifest(body.manifest, scene_id)
            revision = scene["revision"] + 1
            revision_id = new_id("rev")
            now = iso(utcnow())
            try:
                encoded = json.dumps(body.manifest, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
            except (TypeError, ValueError):
                raise HTTPException(422, detail={"code": "invalid_manifest", "message": "Manifest contains unsupported or non-finite values"})
            db.execute("INSERT INTO scene_revisions(id,scene_id,revision_number,manifest_json,created_at) VALUES(?,?,?,?,?)",
                       (revision_id, scene_id, revision, encoded, now))
            db.execute("UPDATE scenes SET revision=?,updated_at=? WHERE id=?", (revision, now, scene_id))
        return {"id": revision_id, "sceneId": scene_id, "revision": revision, "createdAt": now}

    @app.post("/api/v1/scenes/{scene_id}/duplicate", status_code=201)
    def duplicate_scene(scene_id: str, body: DuplicateScene, owner_id: str = Depends(get_user)):
        with db_session() as db:
            source = owned_scene(db, scene_id, owner_id)
            if source["revision"] == 0:
                raise HTTPException(409, detail={"code": "revision_required", "message": "Cannot duplicate a Scene without a saved revision"})
            revision_row = db.execute("SELECT manifest_json FROM scene_revisions WHERE scene_id=? AND revision_number=?",
                                      (scene_id, source["revision"])).fetchone()
            manifest = json.loads(revision_row["manifest_json"])
            copied_id = new_id("scene")
            manifest["scene"]["sourceSceneId"] = scene_id
            manifest["scene"]["id"] = copied_id
            if body.title:
                manifest["scene"]["title"] = body.title
            now = iso(utcnow())
            db.execute("INSERT INTO scenes(id,owner_id,title,description,visibility,status,revision,created_at,updated_at) VALUES(?,?,?,?,?,'draft',1,?,?)",
                       (copied_id, owner_id, body.title or source["title"], source["description"], source["visibility"], now, now))
            db.execute("INSERT INTO scene_revisions(id,scene_id,revision_number,manifest_json,created_at) VALUES(?,?,?,?,?)",
                       (new_id("rev"), copied_id, 1, json.dumps(manifest, ensure_ascii=False), now))
        return {"id": copied_id, "sourceSceneId": scene_id, "revision": 1, "status": "draft", "createdAt": now}

    @app.post("/api/v1/sl/gateways", status_code=201)
    def create_gateway(body: GatewayCreate, owner_id: str = Depends(get_user)):
        try:
            sl_owner_id = str(uuid.UUID(body.sl_owner_id))
        except ValueError:
            raise HTTPException(400, detail={"code": "invalid_request", "message": "sl_owner_id must be a UUID"})
        gateway_id = new_id("gw")
        token = secrets.token_urlsafe(32)
        now = iso(utcnow())
        with db_session() as db:
            db.execute("INSERT INTO gateways(id,owner_id,token_hash,sl_owner_id,created_at) VALUES(?,?,?,?,?)",
                       (gateway_id, owner_id, digest(token), sl_owner_id, now))
        return {"gatewayId": gateway_id, "gatewayToken": token, "slOwnerId": sl_owner_id, "createdAt": now,
                "warning": "Store this token securely; it is shown only once."}

    @app.post("/api/v1/sl/gateways/{gateway_id}/rotate")
    def rotate_gateway(gateway_id: str, owner_id: str = Depends(get_user)):
        token = secrets.token_urlsafe(32)
        with db_session() as db:
            row = db.execute("SELECT id FROM gateways WHERE id=? AND owner_id=? AND revoked_at IS NULL",
                             (gateway_id, owner_id)).fetchone()
            if row is None:
                raise HTTPException(404, detail={"code": "not_found", "message": "Gateway not found"})
            db.execute("UPDATE gateways SET token_hash=?,rotated_at=? WHERE id=?", (digest(token), iso(utcnow()), gateway_id))
        return {"gatewayId": gateway_id, "gatewayToken": token, "warning": "Store this token securely; it is shown only once."}

    @app.delete("/api/v1/sl/gateways/{gateway_id}", status_code=204)
    def revoke_gateway(gateway_id: str, owner_id: str = Depends(get_user)):
        now = iso(utcnow())
        with db_session() as db:
            cursor = db.execute("UPDATE gateways SET revoked_at=? WHERE id=? AND owner_id=? AND revoked_at IS NULL",
                                (now, gateway_id, owner_id))
            if cursor.rowcount == 0:
                raise HTTPException(404, detail={"code": "not_found", "message": "Gateway not found"})
        return None

    @app.put("/api/v1/sl/gateways/{gateway_id}/binding")
    def bind_gateway(gateway_id: str, body: GatewayBinding, owner_id: str = Depends(get_user)):
        with db_session() as db:
            gateway = db.execute("SELECT id FROM gateways WHERE id=? AND owner_id=? AND revoked_at IS NULL",
                                 (gateway_id, owner_id)).fetchone()
            scene = owned_scene(db, body.scene_id, owner_id)
            if gateway is None:
                raise HTTPException(404, detail={"code": "not_found", "message": "Gateway not found"})
            if scene["status"] != "published":
                raise HTTPException(409, detail={"code": "scene_not_published", "message": "Only published Scenes can be bound"})
            db.execute("""INSERT INTO region_bindings(gateway_id,scene_id,region_name,region_corner,enabled)
                          VALUES(?,?,?,?,?) ON CONFLICT(gateway_id) DO UPDATE SET scene_id=excluded.scene_id,
                          region_name=excluded.region_name,region_corner=excluded.region_corner,enabled=excluded.enabled""",
                       (gateway_id, body.scene_id, body.region_name, body.region_corner, int(body.enabled)))
        return {"gatewayId": gateway_id, "sceneId": body.scene_id, "regionName": body.region_name,
                "regionCorner": body.region_corner, "enabled": body.enabled}

    @app.put("/api/v1/sl/parcels/panorama-binding")
    def upsert_parcel_panorama_binding(body: ParcelPanoramaBinding, owner_id: str = Depends(get_user)):
        try:
            region_id = str(uuid.UUID(body.region_id))
            parcel_id = str(uuid.UUID(body.parcel_id))
        except ValueError:
            raise HTTPException(400, detail={"code": "invalid_parcel_identity", "message": "region_id and parcel_id must be UUIDs"})
        now = iso(utcnow())
        with db_session() as db:
            scene = owned_scene(db, body.scene_id, owner_id)
            if scene["status"] != "published":
                raise HTTPException(409, detail={"code": "scene_not_published", "message": "Only published Scenes can be bound"})
            existing = db.execute("""SELECT * FROM parcel_panorama_bindings
                WHERE grid_id=? AND region_id=? AND region_handle=? AND parcel_id=?""",
                (body.grid_id, region_id, body.region_handle, parcel_id)).fetchone()
            if existing and existing["owner_id"] != owner_id:
                raise HTTPException(409, detail={"code": "parcel_binding_conflict", "message": "This SL parcel is already bound by another owner"})
            if existing:
                revision = existing["revision"] + 1
                db.execute("""UPDATE parcel_panorama_bindings SET scene_id=?, revision=?, active=?, updated_at=?
                    WHERE id=?""", (body.scene_id, revision, int(body.active), now, existing["id"]))
                binding_id = existing["id"]
            else:
                revision = 1
                binding_id = new_id("parcel")
                db.execute("""INSERT INTO parcel_panorama_bindings
                    (id,owner_id,scene_id,grid_id,region_id,region_handle,parcel_id,revision,active,created_at,updated_at)
                    VALUES(?,?,?,?,?,?,?,?,?,?,?)""",
                    (binding_id, owner_id, body.scene_id, body.grid_id, region_id, body.region_handle,
                     parcel_id, revision, int(body.active), now, now))
        return {"bindingId": binding_id, "sceneId": body.scene_id, "gridId": body.grid_id,
                "regionId": region_id, "regionHandle": body.region_handle, "parcelId": parcel_id,
                "revision": revision, "active": body.active, "updatedAt": now}

    @app.delete("/api/v1/sl/parcels/panorama-bindings/{binding_id}", status_code=204)
    def delete_parcel_panorama_binding(binding_id: str, owner_id: str = Depends(get_user)):
        with db_session() as db:
            cursor = db.execute("DELETE FROM parcel_panorama_bindings WHERE id=? AND owner_id=?",
                                (binding_id, owner_id))
            if cursor.rowcount == 0:
                raise HTTPException(404, detail={"code": "not_found", "message": "Parcel panorama binding not found"})
        return None

    @app.get("/api/v1/sl/parcels/panorama/resolve")
    def resolve_parcel_panorama(grid_id: str, region_id: str, region_handle: int,
                                parcel_id: str, owner_id: str | None = Depends(get_optional_user)):
        try:
            normalized_region_id = str(uuid.UUID(region_id))
            normalized_parcel_id = str(uuid.UUID(parcel_id))
        except ValueError:
            raise HTTPException(400, detail={"code": "invalid_parcel_identity", "message": "region_id and parcel_id must be UUIDs"})
        with db_session() as db:
            row = db.execute("""SELECT b.*,s.title,s.description,s.visibility,s.status,s.revision AS current_revision
                FROM parcel_panorama_bindings b JOIN scenes s ON s.id=b.scene_id
                WHERE b.grid_id=? AND b.region_id=? AND b.region_handle=? AND b.parcel_id=? AND b.active=1""",
                (grid_id, normalized_region_id, region_handle, normalized_parcel_id)).fetchone()
            if row is None or row["status"] != "published":
                raise HTTPException(404, detail={"code": "panorama_not_found", "message": "No active panorama is bound to this parcel"})
            if row["visibility"] == "private" and row["owner_id"] != owner_id:
                raise HTTPException(403, detail={"code": "scene_forbidden", "message": "This Scene is private"})
            revision = db.execute("SELECT manifest_json FROM scene_revisions WHERE scene_id=? AND revision_number=?",
                                  (row["scene_id"], row["current_revision"])).fetchone()
            if revision is None:
                raise HTTPException(404, detail={"code": "scene_revision_not_found", "message": "Published Scene revision is unavailable"})
            manifest = json.loads(revision["manifest_json"])
            environment = manifest.get("content", {}).get("environment")
            if not isinstance(environment, dict) or not isinstance(environment.get("image"), str):
                asset_delivery = {"status": "unsupported_scene", "message": "Native panorama presentation requires an environment image"}
            else:
                asset_root = Path(os.getenv("INREALM_ASSET_ROOT", str(Path(db_path).resolve().parent / "scene-assets"))).resolve()
                environment_path = (asset_root / row["scene_id"] / str(row["current_revision"]) / environment["image"]).resolve()
                if asset_root not in environment_path.parents or not environment_path.is_file():
                    asset_delivery = {"status": "assets_not_uploaded", "message": "The immutable Scene Pack assets have not been uploaded"}
                else:
                    raw_grant = secrets.token_urlsafe(32)
                    expires = utcnow() + timedelta(minutes=2)
                    db.execute("""INSERT INTO viewer_asset_grants
                        (token_hash,binding_id,binding_revision,scene_id,revision_number,owner_id,expires_at,created_at)
                        VALUES(?,?,?,?,?,?,?,?)""",
                        (digest(raw_grant), row["id"], row["revision"], row["scene_id"],
                         row["current_revision"], owner_id, iso(expires), iso(utcnow())))
                    base_url = os.getenv("INREALM_PUBLIC_BASE_URL", "https://inrealm.example").rstrip("/")
                    asset_base = f"{base_url}/api/v1/viewer/assets/{raw_grant}/"
                    asset_delivery = {
                        "status": "ready",
                        "scope": "single-parcel-scene-revision",
                        "expiresAt": iso(expires),
                        "assetBaseUrl": asset_base,
                        "panoramaAssetUri": asset_base + environment["image"],
                    }
        return {"presentationMode": "panorama", "bindingId": row["id"], "bindingRevision": row["revision"],
                "sceneId": row["scene_id"], "sceneRevision": row["current_revision"],
                "title": row["title"], "manifest": manifest, "assetDelivery": asset_delivery}

    @app.get("/api/v1/viewer/assets/{grant}/{asset_path:path}")
    def fetch_viewer_asset(grant: str, asset_path: str, response: Response):
        response.headers["Cache-Control"] = "private, no-store"
        response.headers["Referrer-Policy"] = "no-referrer"
        with db_session() as db:
            row = db.execute("""SELECT g.*,b.active,b.revision AS current_binding_revision,
                                       s.status,s.visibility,s.owner_id AS scene_owner_id
                                FROM viewer_asset_grants g
                                JOIN parcel_panorama_bindings b ON b.id=g.binding_id
                                JOIN scenes s ON s.id=g.scene_id
                                WHERE g.token_hash=?""", (digest(grant),)).fetchone()
            if row is None or not row["active"] or row["current_binding_revision"] != row["binding_revision"]:
                raise HTTPException(404, detail={"code": "asset_grant_expired", "message": "Viewer asset grant is invalid or expired"})
            if row["status"] != "published" or (row["visibility"] == "private" and row["scene_owner_id"] != row["owner_id"]):
                raise HTTPException(404, detail={"code": "asset_grant_expired", "message": "Viewer asset grant is invalid or expired"})
            expires = datetime.fromisoformat(row["expires_at"].replace("Z", "+00:00"))
            if utcnow() >= expires:
                raise HTTPException(404, detail={"code": "asset_grant_expired", "message": "Viewer asset grant is invalid or expired"})
            revision = db.execute("SELECT manifest_json FROM scene_revisions WHERE scene_id=? AND revision_number=?",
                                  (row["scene_id"], row["revision_number"])).fetchone()
            if revision is None:
                raise HTTPException(404, detail={"code": "asset_not_found", "message": "Viewer asset is unavailable"})
        try:
            refs = validate_scene_pack_manifest(json.loads(revision["manifest_json"]))
        except ScenePackError:
            raise HTTPException(404, detail={"code": "asset_not_found", "message": "Viewer asset is unavailable"})
        if asset_path not in refs:
            raise HTTPException(404, detail={"code": "asset_not_found", "message": "Viewer asset is unavailable"})
        asset_root = Path(os.getenv("INREALM_ASSET_ROOT", str(Path(db_path).resolve().parent / "scene-assets"))).resolve()
        target = (asset_root / row["scene_id"] / str(row["revision_number"]) / asset_path).resolve()
        if asset_root not in target.parents or not target.is_file():
            raise HTTPException(404, detail={"code": "asset_not_found", "message": "Viewer asset is unavailable"})
        media_type = mimetypes.guess_type(target.name)[0] or "application/octet-stream"
        return FileResponse(target, media_type=media_type, headers={"X-Content-Type-Options": "nosniff"})

    @app.post("/api/v1/sl/region-presence")
    def region_presence(body: PresenceRequest, gateway: sqlite3.Row = Depends(get_gateway)):
        try:
            visitor_id = str(uuid.UUID(body.avatar_id))
            owner_id = str(uuid.UUID(body.gateway_owner_id))
        except ValueError:
            raise HTTPException(400, detail={"code": "invalid_request", "message": "Avatar and gateway owner IDs must be UUIDs"})
        if owner_id != gateway["sl_owner_id"]:
            raise HTTPException(403, detail={"code": "gateway_owner_mismatch", "message": "SL object owner does not match gateway configuration"})
        now = utcnow()
        with db_session() as db:
            binding = db.execute("SELECT * FROM region_bindings WHERE gateway_id=? AND enabled=1",
                                 (gateway["id"],)).fetchone()
            if binding is None or binding["region_name"] != body.region_name or binding["region_corner"] != body.region_corner:
                raise HTTPException(404, detail={"code": "scene_binding_not_found", "message": "No Scene is configured for this region"})
            scene = db.execute("SELECT * FROM scenes WHERE id=? AND status='published' AND visibility IN ('public','unlisted')",
                               (binding["scene_id"],)).fetchone()
            if scene is None:
                raise HTTPException(404, detail={"code": "scene_not_found", "message": "Published Scene is unavailable"})
            recent = db.execute("SELECT created_at FROM preview_tickets WHERE gateway_id=? AND visitor_id=? ORDER BY created_at DESC LIMIT 1",
                                (gateway["id"], visitor_id)).fetchone()
            if recent:
                last = datetime.fromisoformat(recent["created_at"].replace("Z", "+00:00"))
                if now - last < timedelta(seconds=30):
                    raise HTTPException(429, detail={"code": "rate_limited", "message": "Please wait before requesting another preview"})
            raw_ticket = secrets.token_urlsafe(32)
            expires = now + timedelta(minutes=5)
            db.execute("INSERT INTO preview_tickets(token_hash,scene_id,revision_number,visitor_id,gateway_id,region_name,region_corner,expires_at,created_at) VALUES(?,?,?,?,?,?,?,?,?)",
                       (digest(raw_ticket), scene["id"], scene["revision"], visitor_id, gateway["id"], body.region_name, body.region_corner, iso(expires), iso(now)))
        base_url = os.getenv("INREALM_PUBLIC_BASE_URL", "https://inrealm.example").rstrip("/")
        return {"avatar_id": visitor_id, "url": base_url + "/preview/" + raw_ticket}

    @app.get("/api/v1/preview/{ticket}")
    def redeem_preview(ticket: str, response: Response):
        response.headers["Cache-Control"] = "no-store"
        response.headers["Referrer-Policy"] = "no-referrer"
        with db_session() as db:
            row = db.execute("""SELECT t.*,s.title,s.description,s.visibility,s.status
                                FROM preview_tickets t
                                JOIN scenes s ON s.id=t.scene_id
                                JOIN gateways g ON g.id=t.gateway_id AND g.revoked_at IS NULL
                                  AND (g.rotated_at IS NULL OR t.created_at >= g.rotated_at)
                                JOIN region_bindings b ON b.gateway_id=t.gateway_id
                                  AND b.scene_id=t.scene_id AND b.region_name=t.region_name
                                  AND b.region_corner=t.region_corner AND b.enabled=1
                                WHERE t.token_hash=?""", (digest(ticket),)).fetchone()
            if row is None:
                raise HTTPException(404, detail={"code": "preview_not_found", "message": "Preview link is invalid or expired"})
            if row["status"] != "published" or row["visibility"] not in ("public", "unlisted"):
                raise HTTPException(404, detail={"code": "preview_not_found", "message": "Preview link is invalid or expired"})
            expires = datetime.fromisoformat(row["expires_at"].replace("Z", "+00:00"))
            if utcnow() >= expires:
                raise HTTPException(404, detail={"code": "preview_not_found", "message": "Preview link is invalid or expired"})
            revision = db.execute("SELECT manifest_json FROM scene_revisions WHERE scene_id=? AND revision_number=?",
                                  (row["scene_id"], row["revision_number"])).fetchone()
            if revision is None:
                raise HTTPException(404, detail={"code": "preview_not_found", "message": "Preview content is unavailable"})
        return {"mode": "read-only-preview", "sceneId": row["scene_id"], "title": row["title"],
                "description": row["description"], "manifest": json.loads(revision["manifest_json"]),
                "expiresAt": row["expires_at"], "ticketScope": "read-only-scene-preview",
                "assetBaseUrl": f"/api/v1/preview/{ticket}/assets/"}

    @app.get("/api/v1/preview/{ticket}/assets/{asset_path:path}")
    def fetch_preview_asset(ticket: str, asset_path: str, response: Response):
        response.headers["Cache-Control"] = "private, no-store"
        response.headers["Referrer-Policy"] = "no-referrer"
        with db_session() as db:
            row = db.execute("""SELECT t.*,s.visibility,s.status
                                FROM preview_tickets t
                                JOIN scenes s ON s.id=t.scene_id
                                JOIN gateways g ON g.id=t.gateway_id AND g.revoked_at IS NULL
                                  AND (g.rotated_at IS NULL OR t.created_at >= g.rotated_at)
                                JOIN region_bindings b ON b.gateway_id=t.gateway_id
                                  AND b.scene_id=t.scene_id AND b.region_name=t.region_name
                                  AND b.region_corner=t.region_corner AND b.enabled=1
                                WHERE t.token_hash=?""", (digest(ticket),)).fetchone()
            if row is None or row["status"] != "published" or row["visibility"] not in ("public", "unlisted"):
                raise HTTPException(404, detail={"code": "asset_not_found", "message": "Preview asset is unavailable"})
            expires = datetime.fromisoformat(row["expires_at"].replace("Z", "+00:00"))
            if utcnow() >= expires:
                raise HTTPException(404, detail={"code": "asset_not_found", "message": "Preview asset is unavailable"})
            revision = db.execute("SELECT manifest_json FROM scene_revisions WHERE scene_id=? AND revision_number=?",
                                  (row["scene_id"], row["revision_number"])).fetchone()
            if revision is None:
                raise HTTPException(404, detail={"code": "asset_not_found", "message": "Preview asset is unavailable"})
        manifest = json.loads(revision["manifest_json"])
        try:
            refs = validate_scene_pack_manifest(manifest)
        except ScenePackError:
            raise HTTPException(404, detail={"code": "asset_not_found", "message": "Preview asset is unavailable"})
        if asset_path not in refs:
            raise HTTPException(404, detail={"code": "asset_not_found", "message": "Preview asset is unavailable"})
        asset_root = Path(os.getenv("INREALM_ASSET_ROOT", str(Path(db_path).resolve().parent / "scene-assets"))).resolve()
        target = (asset_root / row["scene_id"] / str(row["revision_number"]) / asset_path).resolve()
        if asset_root not in target.parents or not target.is_file():
            raise HTTPException(404, detail={"code": "asset_not_found", "message": "Preview asset is unavailable"})
        media_type = mimetypes.guess_type(target.name)[0] or "application/octet-stream"
        return FileResponse(target, media_type=media_type, headers={"X-Content-Type-Options": "nosniff"})

    return app


app = create_app()
