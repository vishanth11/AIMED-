"""Backend configuration following repository conventions and environment overrides."""

from __future__ import annotations

from dataclasses import dataclass
import os
from pathlib import Path


BACKEND_ROOT = Path(__file__).resolve().parent
PROJECT_ROOT = BACKEND_ROOT.parent
LIBRARY_ROOT = BACKEND_ROOT / "aimed_library"


@dataclass(frozen=True)
class BackendConfig:
    """Runtime settings for the AIMED Device Design Library backend."""

    db_path: Path
    storage_dir: Path
    library_root: Path
    max_upload_bytes: int = 10 * 1024 * 1024
    default_dev_user: str = "demo_user"
    require_auth_header: bool = False


def get_backend_config(
    db_path: str | Path | None = None,
    storage_dir: str | Path | None = None,
) -> BackendConfig:
    """Load backend settings with safe defaults and environment-variable overrides."""
    resolved_db = Path(db_path) if db_path is not None else Path(
        os.environ.get("AIMED_DB_PATH", str(PROJECT_ROOT / "data" / "aimed_library.sqlite3"))
    )
    resolved_storage = Path(storage_dir) if storage_dir is not None else Path(
        os.environ.get("AIMED_STORAGE_DIR", str(PROJECT_ROOT / "data" / "design_assets"))
    )
    max_bytes = int(os.environ.get("AIMED_MAX_UPLOAD_BYTES", str(10 * 1024 * 1024)))
    require_auth = os.environ.get("AIMED_REQUIRE_AUTH", "false").lower() == "true"
    return BackendConfig(
        db_path=resolved_db,
        storage_dir=resolved_storage,
        library_root=LIBRARY_ROOT,
        max_upload_bytes=max_bytes,
        require_auth_header=require_auth,
    )
