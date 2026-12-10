"""Content-addressed local filesystem storage with bounded-memory streaming."""
from __future__ import annotations

import hashlib
import os
import re
import tempfile
from pathlib import Path
from typing import BinaryIO

from .config import MAX_ASSET_BYTES, STORAGE_DIR

_SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
CHUNK_SIZE = 1024 * 1024


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def storage_path(sha256: str) -> Path:
    if not _SHA256_RE.fullmatch(sha256):
        raise ValueError("Invalid SHA-256 digest")
    return STORAGE_DIR / sha256[:2] / sha256[2:4] / sha256


def put_stream(source: BinaryIO, *, max_bytes: int = MAX_ASSET_BYTES) -> tuple[str, int]:
    """Hash and persist a binary stream without buffering the whole asset in memory."""
    STORAGE_DIR.mkdir(parents=True, exist_ok=True)
    digest = hashlib.sha256()
    total = 0
    temp_name: str | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="wb", dir=STORAGE_DIR, prefix=".upload-", delete=False
        ) as target:
            temp_name = target.name
            while True:
                chunk = source.read(CHUNK_SIZE)
                if not chunk:
                    break
                total += len(chunk)
                if total > max_bytes:
                    raise ValueError(f"Asset exceeds {max_bytes} byte limit")
                digest.update(chunk)
                target.write(chunk)
            target.flush()
            os.fsync(target.fileno())

        hexdigest = digest.hexdigest()
        final_path = storage_path(hexdigest)
        final_path.parent.mkdir(parents=True, exist_ok=True)
        if final_path.exists():
            os.unlink(temp_name)
        else:
            os.replace(temp_name, final_path)
        temp_name = None
        return hexdigest, total
    finally:
        if temp_name is not None:
            try:
                os.unlink(temp_name)
            except FileNotFoundError:
                pass


def put_bytes(data: bytes) -> str:
    if len(data) > MAX_ASSET_BYTES:
        raise ValueError(f"Asset exceeds {MAX_ASSET_BYTES} byte limit")
    from io import BytesIO

    digest, _ = put_stream(BytesIO(data))
    return digest


def get_bytes(sha256: str) -> bytes | None:
    path = storage_path(sha256)
    if not path.is_file():
        return None
    return path.read_bytes()


def exists(sha256: str) -> bool:
    return storage_path(sha256).is_file()


def get_path(sha256: str) -> Path | None:
    """Return a validated existing path for FileResponse/streaming delivery."""
    path = storage_path(sha256)
    return path if path.is_file() else None
