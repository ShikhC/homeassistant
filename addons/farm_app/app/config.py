"""Runtime configuration for the Farm App (HA Add-on, Docker/NAS, or local dev)."""
from __future__ import annotations

import os
import pathlib
import secrets


def _env(*names: str, default: str = "") -> str:
    for name in names:
        val = os.environ.get(name, "").strip()
        if val:
            return val
    return default


class Settings:
    def __init__(
        self,
        *,
        db_path: pathlib.Path | None = None,
        ha_url: str | None = None,
        ha_token: str | None = None,
        secret_key: str | None = None,
        default_admin_user: str | None = None,
        default_admin_password: str | None = None,
        poll_interval_s: float | None = None,
        demo_mode: bool | None = None,
    ) -> None:
        # Inside a Home Assistant Add-on, SUPERVISOR_TOKEN is automatically injected.
        supervisor_token = _env("SUPERVISOR_TOKEN")
        self.ha_url: str = (
            ha_url
            if ha_url is not None
            else (_env("HA_URL") or ("http://supervisor/core" if supervisor_token else ""))
        )
        self.ha_token: str = (
            ha_token if ha_token is not None else (_env("HA_TOKEN") or supervisor_token)
        )

        if db_path is not None:
            self.db_path = pathlib.Path(db_path)
        else:
            data_dir = _env("FARM_DATA_DIR")
            if _env("FARM_DB_PATH"):
                default_db = _env("FARM_DB_PATH")
            elif data_dir:
                default_db = str(pathlib.Path(data_dir) / "farm.db")
            elif pathlib.Path("/data").exists():
                default_db = "/data/farm.db"
            else:
                default_db = str(
                    pathlib.Path(__file__).resolve().parent.parent / "data" / "farm.db"
                )
            self.db_path = pathlib.Path(default_db)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)

        # Persist a random signing key beside the DB so sessions survive restarts.
        key_val = secret_key if secret_key is not None else _env("FARM_SECRET_KEY")
        if key_val:
            self.secret_key = key_val
        else:
            key_file = self.db_path.parent / ".session_secret"
            if key_file.exists():
                self.secret_key = key_file.read_text(encoding="utf-8").strip()
            else:
                self.secret_key = secrets.token_urlsafe(32)
                key_file.write_text(self.secret_key, encoding="utf-8")

        self.port: int = int(_env("FARM_PORT", default="8099"))
        self.poll_interval_s: float = (
            float(poll_interval_s)
            if poll_interval_s is not None
            else float(_env("FARM_POLL_INTERVAL_S", "POLL_INTERVAL_S", default="5"))
        )
        self.default_admin_user: str = (
            default_admin_user
            if default_admin_user is not None
            else _env("FARM_ADMIN_USER", "ADMIN_USER", default="admin")
        )
        self.default_admin_password: str = (
            default_admin_password
            if default_admin_password is not None
            else _env("FARM_ADMIN_PASSWORD", "ADMIN_PASSWORD", default="farmadmin123")
        )
        if demo_mode is not None:
            self.demo_mode = bool(demo_mode)
        else:
            self.demo_mode = (
                _env("FARM_DEMO_MODE").lower() in ("1", "true", "yes")
                or not self.ha_url
            )


def load_settings() -> Settings:
    return Settings()
