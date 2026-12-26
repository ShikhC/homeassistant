"""FastAPI application for the Farm Role-Based Irrigation & Fertigation App."""
from __future__ import annotations

import asyncio
import contextlib
import pathlib
import sqlite3
from typing import Any

from fastapi import Depends, FastAPI, HTTPException, Query, Response, status
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .auth import (
    COOKIE_NAME,
    SESSION_TTL_S,
    create_session_token,
    ensure_zones_allowed,
    get_current_user,
    hash_password,
    require_roles,
    verify_password,
)
from .config import Settings, load_settings
from .db import ROLES, FarmDB
from .ha_bridge import HABridge

STATIC_DIR = pathlib.Path(__file__).resolve().parent / "static"


# ---------- Request Models ----------

class LoginReq(BaseModel):
    username: str
    password: str


class PasswordChangeReq(BaseModel):
    current_password: str
    new_password: str = Field(min_length=6, max_length=128)


class RunZonesReq(BaseModel):
    zones: list[int] = Field(min_length=1, max_length=6)
    litres_per_zone: float = Field(gt=0, le=50000)


class FertigateReq(BaseModel):
    zones: list[int] = Field(min_length=1, max_length=6)
    fertiliser_type: str = Field(min_length=1, max_length=80)
    target_kg: float = Field(gt=0, le=100)
    water_litres: float = Field(default=1000, ge=0, le=50000)
    max_minutes: int = Field(default=20, ge=1, le=120)
    source: str = Field(default="app", pattern="^(app|tough|ha)$")
    notes: str = Field(default="", max_length=300)


class SoilSpotCheckReq(BaseModel):
    zone: int = Field(ge=1, le=6)
    moisture_pct: float | None = Field(default=None, ge=0, le=100)
    temp_c: float | None = Field(default=None, ge=-20, le=80)
    ec_ds_m: float | None = Field(default=None, ge=0, le=30)
    pore_ec_ds_m: float | None = Field(default=None, ge=0, le=50)
    source: str = Field(default="s2108", pattern="^(s2108|ms01|manual)$")


class KillSwitchReq(BaseModel):
    allowed: bool


class ScheduleReq(BaseModel):
    enabled: bool | None = None
    start_time: str | None = None
    rain_skip_mm: float | None = Field(default=None, ge=0, le=100)
    peak_litres: dict[str, float] | None = None


class SafetyReq(BaseModel):
    zones_at_once: int | None = Field(default=None, ge=1, le=3)
    overpressure_trip_bar: float | None = Field(default=None, ge=1.0, le=6.0)
    burst_low_pressure_bar: float | None = Field(default=None, ge=0.0, le=3.0)
    no_flow_trip_s: int | None = Field(default=None, ge=10, le=120)
    resume_delay_s: int | None = Field(default=None, ge=60, le=600)
    fallback_litres: float | None = Field(default=None, ge=0, le=100000)


class FertiliserCreateReq(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    description: str = Field(default="", max_length=200)


class FertiliserUpdateReq(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=80)
    description: str | None = Field(default=None, max_length=200)
    active: bool | None = None


class UserCreateReq(BaseModel):
    username: str = Field(min_length=2, max_length=40, pattern="^[a-zA-Z0-9_.-]+$")
    display_name: str = Field(min_length=1, max_length=80)
    role: str
    password: str = Field(min_length=6, max_length=128)
    allowed_zones: list[int] = Field(default_factory=lambda: [1, 2, 3, 4, 5, 6])


class UserUpdateReq(BaseModel):
    display_name: str | None = Field(default=None, min_length=1, max_length=80)
    role: str | None = None
    allowed_zones: list[int] | None = None
    active: bool | None = None
    password: str | None = Field(default=None, min_length=6, max_length=128)


# ---------- App Factory ----------

def create_app(settings: Settings | None = None) -> FastAPI:
    cfg = settings or load_settings()
    db = FarmDB(cfg.db_path)

    # Bootstrap initial admin if no users exist yet.
    if db.user_count() == 0:
        db.create_user(
            username=cfg.default_admin_user,
            display_name="Farm Admin",
            role="admin",
            password_hash=hash_password(cfg.default_admin_password),
            allowed_zones=[1, 2, 3, 4, 5, 6],
            must_change_password=False,
        )
    if cfg.demo_mode:
        db.seed_demo_data_if_empty()

    bridge = HABridge(cfg, db)

    @contextlib.asynccontextmanager
    async def lifespan(app: FastAPI):
        stop_event = asyncio.Event()

        async def _poller() -> None:
            while not stop_event.is_set():
                await bridge.poll_once()
                try:
                    await asyncio.wait_for(stop_event.wait(), timeout=cfg.poll_interval_s)
                except asyncio.TimeoutError:
                    pass

        task = asyncio.create_task(_poller())
        try:
            yield
        finally:
            stop_event.set()
            task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await task
            db.close()

    app = FastAPI(title="Farm Irrigation & Fertigation App", version="1.0.0", lifespan=lifespan)
    app.state.settings = cfg
    app.state.db = db
    app.state.ha = bridge

    # ---------- Health Check (for Android APK local/Tailscale auto-fallback) ----------

    @app.get("/api/health")
    def health() -> dict[str, Any]:
        return {
            "ok": True,
            "app": "farm_control",
            "mode": "demo" if cfg.demo_mode else "ha",
            "ha_connected": bridge.connected,
        }

    # ---------- Auth Endpoints ----------

    @app.post("/api/auth/login")
    def login(body: LoginReq, response: Response) -> dict[str, Any]:
        user = db.get_user_by_username(body.username)
        if not user or not user["active"] or not verify_password(body.password, user["password_hash"]):
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid username or password")
        token = create_session_token(user["id"], cfg.secret_key)
        response.set_cookie(
            key=COOKIE_NAME,
            value=token,
            max_age=SESSION_TTL_S,
            httponly=True,
            samesite="lax",
        )
        db.log_audit(user["username"], user["role"], "login", "Signed in")
        user.pop("password_hash", None)
        return {"user": user, "token": token}

    @app.post("/api/auth/logout")
    def logout(response: Response) -> dict[str, Any]:
        response.delete_cookie(COOKIE_NAME)
        return {"ok": True}

    @app.get("/api/auth/me")
    def me(user: dict[str, Any] = Depends(get_current_user)) -> dict[str, Any]:
        return {"user": user}

    @app.post("/api/auth/password")
    def change_own_password(
        body: PasswordChangeReq, user: dict[str, Any] = Depends(get_current_user)
    ) -> dict[str, Any]:
        full = db.get_user_by_id(user["id"])
        assert full is not None
        if not verify_password(body.current_password, full["password_hash"]):
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Current password is incorrect")
        db.update_user(user["id"], password_hash=hash_password(body.new_password), must_change_password=False)
        db.log_audit(user["username"], user["role"], "password_change", "Updated own password")
        return {"ok": True}

    # ---------- Live Status ----------

    @app.get("/api/status")
    async def get_status(user: dict[str, Any] = Depends(get_current_user)) -> dict[str, Any]:
        return {
            "user": user,
            "farm": bridge.snapshot_for_user(user),
        }

    # ---------- Control Actions (Role-Enforced) ----------

    @app.post("/api/control/run")
    async def run_zones(
        body: RunZonesReq,
        user: dict[str, Any] = Depends(require_roles("admin", "controller", "caretaker")),
    ) -> dict[str, Any]:
        clean = sorted({z for z in body.zones if 1 <= z <= 6})
        if not clean:
            raise HTTPException(status_code=400, detail="Select at least one valid zone (1-6)")
        ensure_zones_allowed(user, clean)
        litres_vec = [body.litres_per_zone if (z in clean) else 0.0 for z in range(1, 7)]
        res = await bridge.call_service("esphome", "irrigation_run_zones", {"litres": litres_vec})
        db.log_audit(
            user["username"],
            user["role"],
            "run_zones",
            f"Zones {clean}, {body.litres_per_zone:.0f} L each",
        )
        return {"ok": True, "zones": clean, "litres_per_zone": body.litres_per_zone, "bridge": res}

    @app.post("/api/control/stop")
    async def stop_all(
        user: dict[str, Any] = Depends(require_roles("admin", "controller", "caretaker")),
    ) -> dict[str, Any]:
        res = await bridge.call_service("script", "irrigation_stop_all", {})
        db.log_audit(user["username"], user["role"], "stop_all", "Emergency STOP ALL")
        return {"ok": True, "bridge": res}

    @app.post("/api/control/fertigate")
    async def fertigate(
        body: FertigateReq,
        user: dict[str, Any] = Depends(require_roles("admin", "controller", "caretaker")),
    ) -> dict[str, Any]:
        clean = sorted({z for z in body.zones if 1 <= z <= 6})
        if not clean:
            raise HTTPException(status_code=400, detail="Select at least one valid zone (1-6)")
        ensure_zones_allowed(user, clean)

        # Start zone water if requested, then trigger dose with time cap.
        if body.water_litres > 0:
            litres_vec = [body.water_litres if (z in clean) else 0.0 for z in range(1, 7)]
            await bridge.call_service("esphome", "irrigation_run_zones", {"litres": litres_vec})
        res = await bridge.call_service(
            "esphome",
            "irrigation_dose",
            {"kg": body.target_kg, "max_s": body.max_minutes * 60},
        )
        record = db.log_fertigation(
            zones=clean,
            fertiliser_type=body.fertiliser_type,
            target_kg=body.target_kg,
            actual_kg=body.target_kg if cfg.demo_mode else None,
            water_litres=body.water_litres * len(clean),
            triggered_by=user["username"],
            source=body.source,
            status="completed" if cfg.demo_mode else "started",
            notes=body.notes,
        )
        db.log_audit(
            user["username"],
            user["role"],
            "fertigate",
            f"Zones {clean}, {body.fertiliser_type}, {body.target_kg} kg ({body.source})",
        )
        return {"ok": True, "record": record, "bridge": res}

    @app.post("/api/control/soil-spot-check")
    async def soil_spot_check(
        body: SoilSpotCheckReq,
        user: dict[str, Any] = Depends(require_roles("admin", "controller", "caretaker")),
    ) -> dict[str, Any]:
        ensure_zones_allowed(user, [body.zone])
        await bridge.call_service(
            "input_select",
            "select_option",
            {"entity_id": "input_select.s2108_zone", "option": f"Zone {body.zone}"},
        )
        # If user didn't supply manual overrides, snapshot live S2108 values from HA bridge.
        live_soil = bridge.snapshot_for_user(user).get("soil", {})
        rec = db.log_soil(
            zone=body.zone,
            source=body.source,
            moisture_pct=body.moisture_pct if body.moisture_pct is not None else live_soil.get("s2108_moisture_pct"),
            temp_c=body.temp_c if body.temp_c is not None else live_soil.get("s2108_temp_c"),
            ec_ds_m=body.ec_ds_m if body.ec_ds_m is not None else live_soil.get("s2108_ec_ds_m"),
            pore_ec_ds_m=body.pore_ec_ds_m if body.pore_ec_ds_m is not None else live_soil.get("s2108_pore_ec_ds_m"),
            logged_by=user["username"],
        )
        db.log_audit(user["username"], user["role"], "soil_spot_check", f"Tagged S2108 to Zone {body.zone}")
        return {"ok": True, "record": rec}

    @app.post("/api/control/clear-fault")
    async def clear_fault(user: dict[str, Any] = Depends(require_roles("admin"))) -> dict[str, Any]:
        res = await bridge.call_service("script", "irrigation_clear_fault", {})
        db.log_audit(user["username"], user["role"], "clear_fault", "Cleared latched controller fault")
        return {"ok": True, "bridge": res}

    @app.post("/api/control/kill-switch")
    async def kill_switch(
        body: KillSwitchReq, user: dict[str, Any] = Depends(require_roles("admin"))
    ) -> dict[str, Any]:
        svc = "turn_on" if body.allowed else "turn_off"
        res = await bridge.call_service("switch", svc, {"entity_id": "switch.pump"})
        db.log_audit(user["username"], user["role"], "kill_switch", f"7.5 hp pump allowed={body.allowed}")
        return {"ok": True, "allowed": body.allowed, "bridge": res}

    @app.post("/api/control/schedule")
    async def update_schedule(
        body: ScheduleReq, user: dict[str, Any] = Depends(require_roles("admin", "controller"))
    ) -> dict[str, Any]:
        changes: list[str] = []
        if body.enabled is not None:
            await bridge.call_service(
                "input_boolean",
                "turn_on" if body.enabled else "turn_off",
                {"entity_id": "input_boolean.irrigation_schedule"},
            )
            changes.append(f"enabled={body.enabled}")
        if body.start_time is not None:
            await bridge.call_service(
                "input_datetime",
                "set_datetime",
                {"entity_id": "input_datetime.irrigation_start_time", "time": body.start_time},
            )
            changes.append(f"start={body.start_time}")
        if body.rain_skip_mm is not None:
            await bridge.call_service(
                "input_number",
                "set_value",
                {"entity_id": "input_number.irrigation_rain_skip_mm", "value": body.rain_skip_mm},
            )
            changes.append(f"rain_skip={body.rain_skip_mm}mm")
        if body.peak_litres:
            for z_str, val in body.peak_litres.items():
                z = int(z_str)
                if 1 <= z <= 6 and val >= 0:
                    await bridge.call_service(
                        "input_number",
                        "set_value",
                        {"entity_id": f"input_number.irrigation_z{z}_peak_litres", "value": float(val)},
                    )
                    changes.append(f"Z{z}={val:.0f}L")
        db.log_audit(user["username"], user["role"], "update_schedule", ", ".join(changes))
        return {"ok": True, "changes": changes}

    @app.post("/api/control/safety")
    async def update_safety(
        body: SafetyReq, user: dict[str, Any] = Depends(require_roles("admin"))
    ) -> dict[str, Any]:
        fields = [
            ("zones_at_once", "number.irrigation_zones_at_once"),
            ("overpressure_trip_bar", "number.irrigation_overpressure_trip"),
            ("burst_low_pressure_bar", "number.irrigation_burst_low_pressure"),
            ("no_flow_trip_s", "number.irrigation_no_flow_trip_after"),
            ("resume_delay_s", "number.irrigation_resume_after_grid_stable"),
            ("fallback_litres", "number.irrigation_fallback_litres_per_zone"),
        ]
        changes: list[str] = []
        for attr, eid in fields:
            val = getattr(body, attr)
            if val is not None:
                await bridge.call_service("number", "set_value", {"entity_id": eid, "value": val})
                changes.append(f"{attr}={val}")
        db.log_audit(user["username"], user["role"], "update_safety", ", ".join(changes))
        return {"ok": True, "changes": changes}

    # ---------- Analytics (Overall Farm & Per Zone, Role/Zone-Scoped) ----------

    @app.get("/api/analytics/summary")
    def analytics_summary(
        days: int = Query(default=30, ge=1, le=365),
        zone: int | None = Query(default=None, ge=1, le=6),
        user: dict[str, Any] = Depends(get_current_user),
    ) -> dict[str, Any]:
        if zone is not None:
            ensure_zones_allowed(user, [zone])
        allowed = user["allowed_zones"]
        return {
            "days": days,
            "zone_filter": zone,
            "allowed_zones": allowed,
            "water": db.water_analytics(days, allowed, zone),
            "fertigation": db.fertigation_analytics(days, allowed, zone),
            "soil": db.soil_analytics(days, allowed, zone),
        }

    # ---------- Fertiliser Catalog ----------

    @app.get("/api/fertilisers")
    def list_fertilisers(
        include_inactive: bool = False, user: dict[str, Any] = Depends(get_current_user)
    ) -> dict[str, Any]:
        show_all = include_inactive and user["role"] == "admin"
        return {"fertilisers": db.list_fertilisers(include_inactive=show_all)}

    @app.post("/api/fertilisers", status_code=201)
    def add_fertiliser(
        body: FertiliserCreateReq, user: dict[str, Any] = Depends(require_roles("admin"))
    ) -> dict[str, Any]:
        try:
            item = db.add_fertiliser(body.name, body.description)
        except sqlite3.IntegrityError:
            raise HTTPException(status_code=409, detail="Fertiliser type already exists")
        db.log_audit(user["username"], user["role"], "add_fertiliser", item["name"])
        return {"fertiliser": item}

    @app.patch("/api/fertilisers/{fert_id}")
    def update_fertiliser(
        fert_id: int,
        body: FertiliserUpdateReq,
        user: dict[str, Any] = Depends(require_roles("admin")),
    ) -> dict[str, Any]:
        item = db.update_fertiliser(fert_id, name=body.name, description=body.description, active=body.active)
        if not item:
            raise HTTPException(status_code=404, detail="Fertiliser type not found")
        db.log_audit(user["username"], user["role"], "update_fertiliser", f"{item['name']} active={item['active']}")
        return {"fertiliser": item}

    # ---------- User & Role Management (Admin Only) ----------

    @app.get("/api/users")
    def list_users(_: dict[str, Any] = Depends(require_roles("admin"))) -> dict[str, Any]:
        return {"users": db.list_users(), "roles": list(ROLES)}

    @app.post("/api/users", status_code=201)
    def create_user(
        body: UserCreateReq, admin: dict[str, Any] = Depends(require_roles("admin"))
    ) -> dict[str, Any]:
        if body.role not in ROLES:
            raise HTTPException(status_code=400, detail=f"Role must be one of {ROLES}")
        try:
            created = db.create_user(
                username=body.username,
                display_name=body.display_name,
                role=body.role,
                password_hash=hash_password(body.password),
                allowed_zones=body.allowed_zones,
            )
        except sqlite3.IntegrityError:
            raise HTTPException(status_code=409, detail="Username already exists")
        db.log_audit(
            admin["username"],
            admin["role"],
            "create_user",
            f"Created {created['username']} ({created['role']}, zones={created['allowed_zones']})",
        )
        return {"user": created}

    @app.patch("/api/users/{user_id}")
    def update_user(
        user_id: int,
        body: UserUpdateReq,
        admin: dict[str, Any] = Depends(require_roles("admin")),
    ) -> dict[str, Any]:
        if user_id == admin["id"] and body.active is False:
            raise HTTPException(status_code=400, detail="Cannot disable your own admin account")
        if user_id == admin["id"] and body.role is not None and body.role != "admin":
            raise HTTPException(status_code=400, detail="Cannot demote your own admin account")
        if body.role is not None and body.role not in ROLES:
            raise HTTPException(status_code=400, detail=f"Role must be one of {ROLES}")
        updated = db.update_user(
            user_id,
            display_name=body.display_name,
            role=body.role,
            allowed_zones=body.allowed_zones,
            active=body.active,
            password_hash=hash_password(body.password) if body.password else None,
        )
        if not updated:
            raise HTTPException(status_code=404, detail="User not found")
        db.log_audit(
            admin["username"],
            admin["role"],
            "update_user",
            f"Updated {updated['username']} (role={updated['role']}, active={updated['active']})",
        )
        return {"user": updated}

    # ---------- Audit Log ----------

    @app.get("/api/audit")
    def get_audit(
        limit: int = Query(default=100, ge=1, le=500),
        _: dict[str, Any] = Depends(require_roles("admin", "controller")),
    ) -> dict[str, Any]:
        return {"entries": db.list_audit(limit=limit)}

    # ---------- PWA Static Frontend ----------

    if STATIC_DIR.exists():
        app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

    @app.get("/manifest.json")
    def manifest() -> FileResponse:
        return FileResponse(STATIC_DIR / "manifest.json", media_type="application/manifest+json")

    @app.get("/sw.js")
    def service_worker() -> FileResponse:
        return FileResponse(STATIC_DIR / "sw.js", media_type="application/javascript")

    @app.get("/")
    def index() -> FileResponse:
        return FileResponse(STATIC_DIR / "index.html", media_type="text/html")

    return app


app = create_app()
