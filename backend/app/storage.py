"""Content-addressed local filesystem storage."""
from __future__ import annotations

import hashlib
import os
import tempfile
from pathlib import Path
from typing import BinaryIO

from .config import MAX_ASSET_BYTES, STORAGE_DIR


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def storage_path(sha256: str) -> Path:
    # Two-level sharding: ab/cd/<fullhash>
    return STORAGE_DIR / sha256[:2] / sha256[2:4] / sha256


def put_bytes(data: bytes) -> str:
    if len(data) > MAX_ASSET_BYTES:
        raise ValueError(f"Asset exceeds {MAX_ASSET_BYTES} byte limit")
    digest = sha256_bytes(data)
    path = storage_path(digest)
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    return digest


def put_file(fileobj: BinaryIO) -> tuple[str, int]:
    """Stream a seekable file into content-addressed storage without loading it all into RAM."""
    fileobj.seek(0)
    digest = hashlib.sha256()
    total = 0
    fd, temporary_path = tempfile.mkstemp(prefix="upload-", suffix=".tmp", dir=STORAGE_DIR)
    try:
        with os.fdopen(fd, "wb") as target:
            while True:
                chunk = fileobj.read(1024 * 1024)
                if not chunk:
                    break
                total += len(chunk)
                if total > MAX_ASSET_BYTES:
                    raise ValueError(f"Asset exceeds {MAX_ASSET_BYTES} byte limit")
                digest.update(chunk)
                target.write(chunk)
            target.flush()
            os.fsync(target.fileno())

        hexdigest = digest.hexdigest()
        destination = storage_path(hexdigest)
        destination.parent.mkdir(parents=True, exist_ok=True)
        if destination.exists():
            os.unlink(temporary_path)
        else:
            os.replace(temporary_path, destination)
        return hexdigest, total
    except Exception:
        try:
            os.unlink(temporary_path)
        except FileNotFoundError:
            pass
        raise


def get_bytes(sha256: str) -> bytes | None:
    path = storage_path(sha256)
    if not path.is_file():
        return None
    return path.read_bytes()


def exists(sha256: str) -> bool:
    return storage_path(sha256).is_file()