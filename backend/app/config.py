"""Runtime configuration for InRealm2."""
from __future__ import annotations

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = Path(os.getenv("INREALM_DATA_DIR", ROOT / "data"))
STORAGE_DIR = DATA_DIR / "storage"
DB_PATH = DATA_DIR / "inrealm2.db"

# No shared/default credential: deployments must provide a strong secret.
OWNER_API_KEY = os.getenv("INREALM_OWNER_API_KEY", "").strip()
APP_ENV = os.getenv("INREALM_ENV", "development").strip().lower()
if APP_ENV == "production" and len(OWNER_API_KEY) < 32:
    raise RuntimeError("INREALM_OWNER_API_KEY must contain at least 32 characters in production")

# Explicit origins only. Comma-separated, e.g. https://owner.example.com
_raw_origins = os.getenv(
    "INREALM_CORS_ORIGINS",
    "http://127.0.0.1:8000,http://localhost:8000",
)
CORS_ORIGINS = [origin.strip() for origin in _raw_origins.split(",") if origin.strip()]
if "*" in CORS_ORIGINS:
    raise RuntimeError("Wildcard CORS origins are not permitted")

PUBLIC_BASE_URL = os.getenv("INREALM_PUBLIC_BASE_URL", "http://127.0.0.1:8000").rstrip("/")
PREVIEW_TICKET_TTL = int(os.getenv("INREALM_PREVIEW_TICKET_TTL", "300"))
ASSET_GRANT_TTL = int(os.getenv("INREALM_ASSET_GRANT_TTL", "300"))
REGION_PRESENCE_RATE_PER_MINUTE = int(os.getenv("INREALM_PRESENCE_RATE", "30"))
MAX_ASSET_BYTES = 64 * 1024 * 1024

if PREVIEW_TICKET_TTL <= 0 or ASSET_GRANT_TTL <= 0:
    raise RuntimeError("Ticket and grant TTL values must be positive")
if REGION_PRESENCE_RATE_PER_MINUTE <= 0:
    raise RuntimeError("INREALM_PRESENCE_RATE must be positive")

STORAGE_DIR.mkdir(parents=True, exist_ok=True)
DATA_DIR.mkdir(parents=True, exist_ok=True)
