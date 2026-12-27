"""FastAPI application for the Farm Role-Based Narrative Irrigation & Fertigation App."""
from __future__ import annotations

import asyncio
import contextlib
import datetime as dt
import pathlib
import sqlite3
from typing import Any

from fastapi import Depends, FastAPI, HTTPException, Query, Response, status
from fastapi.responses import FileResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .auth import (
    COOKIE_NAME,
    SESSION_TTL_S,
    create_session_token,
    ensure_zones_allowed,
    get_current_user,
    hash_password,
    require_real_admin,
    require_roles,
    verify_password,
)
from .config import Settings, load_settings
from .crops import export_schedule_csv, parse_schedule_csv
from .db import ROLES, FarmDB
from .ha_bridge import VALID_SKY_SCENES, HABridge

STATIC_DIR = pathlib.Path(__file__).resolve().parent / "static"
APP_VERSION = "1.7.0"


# ---------- Request Models ----------

class LoginReq(BaseModel):
    username: str
    password: str


class PasswordChangeReq(BaseModel):
    current_password: str
    new_password: str = Field(min_length=6, max_length=128)


class RunZonesReq(BaseModel):
    zones: list[int] = Field(min_length=1, max_length=6)
    mode: str = Field(default="litres", pattern="^(litres|time)$")
    litres_per_zone: float | None = Field(default=None, gt=0, le=50000)
    minutes_per_zone: float | None = Field(default=None, gt=0, le=360)


class FertigateReq(BaseModel):
    zones: list[int] = Field(min_length=1, max_length=6)
    fertiliser_type: str = Field(min_length=1, max_length=80)
    target_kg: float = Field(gt=0, le=500)
    unit: str = Field(default="kg", pattern="^(kg|L|l)$")
    per_zone: bool = Field(default=False)
    water_mode: str = Field(default="litres", pattern="^(litres|time)$")
    water_litres: float = Field(default=1000, ge=0, le=50000)
    water_minutes: float | None = Field(default=None, ge=0, le=360)
    max_minutes: int = Field(default=20, ge=1, le=120)
    source: str = Field(default="app", pattern="^(app|tough|ha)$")
    notes: str = Field(default="", max_length=300)


class RunPlanZoneItemReq(BaseModel):
    zone: int = Field(ge=1, le=6)
    subzone: str = Field(default="both", pattern="^(both|a|b)$")
    water_mode: str = Field(default="litres", pattern="^(litres|time)$")
    water_litres: float | None = Field(default=None, ge=0, le=50000)
    water_minutes: float | None = Field(default=None, ge=0, le=360)
    fert_target: float = Field(default=0.0, ge=0, le=500)


class RunPlanReq(BaseModel):
    """Unified per-zone / per-subzone irrigation & optional single-nutrient fertigation plan."""
    items: list[RunPlanZoneItemReq] = Field(min_length=1, max_length=12)
    fertiliser_type: str | None = Field(default=None, max_length=80)
    fert_unit: str = Field(default="kg", pattern="^(kg|L|l)$")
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
    default_unit: str = Field(default="kg", pattern="^(kg|L|l)$")


class FertiliserUpdateReq(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=80)
    description: str | None = Field(default=None, max_length=200)
    default_unit: str | None = Field(default=None, pattern="^(kg|L|l)$")
    active: bool | None = None


class ZoneConfigUpdateReq(BaseModel):
    label: str | None = Field(default=None, min_length=1, max_length=40)
    crop: str | None = Field(default=None, max_length=60)
    crop_a: str | None = Field(default=None, max_length=60)
    crop_b: str | None = Field(default=None, max_length=60)
    soil_sensor_entity: str | None = Field(default=None, max_length=120)
    dry_pct: float | None = Field(default=None, ge=0, le=80)
    wet_pct: float | None = Field(default=None, ge=10, le=100)


class AppSettingsUpdateReq(BaseModel):
    s2108_override_hours: float | None = Field(default=None, ge=1, le=720)
    weather_entity: str | None = Field(default=None, max_length=120)
    weather_preview: str | None = Field(default=None, max_length=30)


class PreviewRunReq(BaseModel):
    enabled: bool


class CropStepReq(BaseModel):
    stage_name: str = Field(min_length=1, max_length=80)
    day_from: int = Field(ge=1, le=365)
    day_to: int = Field(ge=1, le=365)
    every_n_days: int = Field(default=4, ge=1, le=90)
    fertiliser_type: str = Field(default="", max_length=80)
    dose_per_zone: float = Field(default=0.0, ge=0, le=500)
    unit: str = Field(default="kg", pattern="^(kg|L|l)$")
    water_litres: float = Field(default=2000.0, ge=0, le=50000)
    notes: str = Field(default="", max_length=300)


class CropScheduleReq(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    description: str = Field(default="", max_length=400)
    steps: list[CropStepReq] = Field(min_length=1, max_length=60)


class CropScheduleCsvImportReq(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    description: str = Field(default="", max_length=400)
    csv_text: str = Field(min_length=5, max_length=200000)


class ZonePlantingReq(BaseModel):
    zone: int = Field(ge=1, le=6)
    subzone: str = Field(default="both", pattern="^(both|a|b)$")
    schedule_id: int = Field(ge=1)
    sow_date: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")
    variety: str = Field(default="", max_length=80)
    notes: str = Field(default="", max_length=300)


class BatchPlantingReq(BaseModel):
    """Tag any multi-subzone acreage block (e.g. ['1a', '1b', '2a'] = ~1.5 acres) in one action."""
    slots: list[str] = Field(min_length=1, max_length=12)
    schedule_id: int = Field(ge=1)
    sow_date: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")
    variety: str = Field(default="", max_length=80)
    notes: str = Field(default="", max_length=300)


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

    app = FastAPI(title="Farm Irrigation & Fertigation App", version=APP_VERSION, lifespan=lifespan)
    app.state.settings = cfg
    app.state.db = db
    app.state.ha = bridge

    # ---------- Health Check (for Android APK local/Tailscale auto-fallback) ----------

    @app.get("/api/health")
    def health() -> dict[str, Any]:
        return {
            "ok": True,
            "app": "farm_control",
            "version": APP_VERSION,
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
        user["real_role"] = user["role"]
        user["real_username"] = user["username"]
        user["impersonating"] = False
        user["impersonated_label"] = ""
        return {"user": user, "token": token}

    @app.post("/api/auth/logout")
    def logout(response: Response) -> dict[str, Any]:
        response.delete_cookie(COOKIE_NAME)
        return {"ok": True}

    @app.get("/api/auth/me")
    def me(user: dict[str, Any] = Depends(get_current_user)) -> dict[str, Any]:
        return {"user": user}

    @app.get("/api/auth/view-as-options")
    def view_as_options(_: dict[str, Any] = Depends(require_real_admin)) -> dict[str, Any]:
        """Real Admin only: returns available roles + user accounts for the View-As dropdown."""
        users = [
            {
                "id": u["id"],
                "username": u["username"],
                "display_name": u["display_name"],
                "role": u["role"],
                "allowed_zones": u["allowed_zones"],
                "active": u["active"],
            }
            for u in db.list_users()
            if u["active"]
        ]
        return {"roles": list(ROLES), "users": users}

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
            "version": APP_VERSION,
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

        if body.mode == "time":
            if not body.minutes_per_zone or body.minutes_per_zone <= 0:
                raise HTTPException(status_code=400, detail="minutes_per_zone is required when mode='time'")
            litres_map = {
                z: round((body.minutes_per_zone / 60.0) * bridge.zone_expected_flow_m3h(z) * 1000.0, 1)
                for z in clean
            }
            minutes_map = {z: float(body.minutes_per_zone) for z in clean}
        else:
            if not body.litres_per_zone or body.litres_per_zone <= 0:
                raise HTTPException(status_code=400, detail="litres_per_zone is required when mode='litres'")
            litres_map = {z: float(body.litres_per_zone) for z in clean}
            minutes_map = {
                z: round((litres_map[z] / max(bridge.zone_expected_flow_m3h(z) * 1000.0, 1.0)) * 60.0, 1)
                for z in clean
            }

        litres_vec = [litres_map.get(z, 0.0) for z in range(1, 7)]
        res = await bridge.call_service("esphome", "irrigation_run_zones", {"litres": litres_vec})

        # Create live mission record so the narrative UI & water-fill map track exact progress
        max_parallel = int(bridge._snapshot.get("safety", {}).get("zones_at_once") or 1)
        zone_items = []
        for idx, z in enumerate(clean):
            zone_items.append({
                "zone": z,
                "water_target_l": litres_map[z],
                "water_done_l": 0.0,
                "time_target_min": minutes_map[z],
                "time_done_min": 0.0,
                "status": "in_progress" if idx < max_parallel else "queued",
            })
        run = db.create_run(
            mode=body.mode,
            zone_items=zone_items,
            triggered_by=user["real_username"],
            source="app",
            has_fertigation=False,
        )
        detail = (
            f"Zones {clean}, {body.minutes_per_zone:.1f} min/zone"
            if body.mode == "time"
            else f"Zones {clean}, {body.litres_per_zone:.0f} L/zone"
        )
        db.log_audit(user["real_username"], user["role"], "run_zones", detail)
        return {"ok": True, "zones": clean, "mode": body.mode, "run": run, "bridge": res}

    @app.post("/api/control/stop")
    async def stop_all(
        user: dict[str, Any] = Depends(require_roles("admin", "controller", "caretaker")),
    ) -> dict[str, Any]:
        res = await bridge.call_service("script", "irrigation_stop_all", {})
        db.finish_active_runs(status="stopped")
        bridge.set_preview_run(False)
        db.log_audit(user["real_username"], user["role"], "stop_all", "Emergency STOP ALL")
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

        unit = "L" if body.unit.upper() == "L" else "kg"
        if body.per_zone:
            fert_per_zone = float(body.target_kg)
            total_fert = round(fert_per_zone * len(clean), 2)
        else:
            total_fert = float(body.target_kg)
            fert_per_zone = round(total_fert / len(clean), 2)

        if body.water_mode == "time" and body.water_minutes and body.water_minutes > 0:
            litres_map = {
                z: round((body.water_minutes / 60.0) * bridge.zone_expected_flow_m3h(z) * 1000.0, 1)
                for z in clean
            }
            minutes_map = {z: float(body.water_minutes) for z in clean}
        else:
            litres_map = {z: float(body.water_litres) for z in clean}
            minutes_map = {
                z: round((litres_map[z] / max(bridge.zone_expected_flow_m3h(z) * 1000.0, 1.0)) * 60.0, 1)
                for z in clean
            }

        total_water = round(sum(litres_map.values()), 1)
        if total_water > 0:
            litres_vec = [litres_map.get(z, 0.0) for z in range(1, 7)]
            await bridge.call_service("esphome", "irrigation_run_zones", {"litres": litres_vec})

        bridge.capture_fert_baseline()
        res = await bridge.call_service(
            "esphome",
            "irrigation_dose",
            {"kg": total_fert, "max_s": body.max_minutes * 60},
        )
        record = db.log_fertigation(
            zones=clean,
            fertiliser_type=body.fertiliser_type,
            target_kg=total_fert,
            actual_kg=total_fert if cfg.demo_mode else None,
            water_litres=total_water,
            triggered_by=user["real_username"],
            source=body.source,
            status="started",
            notes=body.notes,
            unit=unit,
        )

        max_parallel = int(bridge._snapshot.get("safety", {}).get("zones_at_once") or 1)
        zone_items = []
        for idx, z in enumerate(clean):
            zone_items.append({
                "zone": z,
                "water_target_l": litres_map[z],
                "water_done_l": 0.0,
                "time_target_min": minutes_map[z],
                "time_done_min": 0.0,
                "fert_target": fert_per_zone,
                "fert_done": 0.0,
                "fert_unit": unit,
                "status": "in_progress" if idx < max_parallel else "queued",
            })
        run = db.create_run(
            mode=body.water_mode,
            zone_items=zone_items,
            triggered_by=user["real_username"],
            source=body.source,
            has_fertigation=True,
            fertiliser_type=body.fertiliser_type,
            fert_unit=unit,
            fertigation_log_id=record["id"],
            notes=body.notes,
        )
        db.log_audit(
            user["real_username"],
            user["role"],
            "fertigate",
            f"Zones {clean}, {body.fertiliser_type}, {total_fert} {unit} ({fert_per_zone} {unit}/zone, {body.source})",
        )
        return {"ok": True, "record": record, "run": run, "bridge": res}

    @app.post("/api/control/run-plan")
    async def run_plan(
        body: RunPlanReq,
        user: dict[str, Any] = Depends(require_roles("admin", "controller", "caretaker")),
    ) -> dict[str, Any]:
        """Start a per-zone / per-subzone custom run (at most 1 nutrient per run)."""
        used_valves: set[tuple[int, str]] = set()
        used_zones: set[int] = set()
        ordered_items: list[RunPlanZoneItemReq] = []
        for it in body.items:
            sub = it.subzone.lower()
            slots = [(it.zone, "a"), (it.zone, "b")] if sub == "both" else [(it.zone, sub)]
            for s in slots:
                if s in used_valves:
                    raise HTTPException(status_code=400, detail=f"Overlapping/duplicate target Zone {s[0]}{s[1]} in run plan")
                used_valves.add(s)
            used_zones.add(it.zone)
            ordered_items.append(it)
        ensure_zones_allowed(user, sorted(used_zones))

        ftype = (body.fertiliser_type or "").strip()
        unit = "L" if body.fert_unit.upper() == "L" else "kg"

        litres_6 = [0.0] * 6
        litres_12 = [0.0] * 12
        any_subzone_split = any(it.subzone != "both" for it in ordered_items)
        zone_rows: list[dict[str, Any]] = []
        fert_zones: list[int] = []
        fert_subzones: list[str] = []
        total_fert = 0.0
        total_water = 0.0
        max_valves = int(bridge._snapshot.get("safety", {}).get("zones_at_once") or 1) * 2
        opened_valves = 0

        for it in ordered_items:
            sub = it.subzone.lower()
            base_flow_m3h = bridge.zone_expected_flow_m3h(it.zone)
            eff_flow_m3h = base_flow_m3h * (0.5 if sub in ("a", "b") else 1.0)
            if it.water_mode == "time":
                if not it.water_minutes or it.water_minutes <= 0:
                    raise HTTPException(status_code=400, detail=f"Zone {it.zone}{'' if sub == 'both' else sub}: water_minutes must be > 0")
                w_min = float(it.water_minutes)
                w_l = round((w_min / 60.0) * eff_flow_m3h * 1000.0, 1)
            else:
                if not it.water_litres or it.water_litres <= 0:
                    raise HTTPException(status_code=400, detail=f"Zone {it.zone}{'' if sub == 'both' else sub}: water_litres must be > 0")
                w_l = float(it.water_litres)
                w_min = round((w_l / max(eff_flow_m3h * 1000.0, 1.0)) * 60.0, 1)

            f_tgt = float(it.fert_target or 0.0) if ftype else 0.0
            if f_tgt > 0:
                if it.zone not in fert_zones:
                    fert_zones.append(it.zone)
                sz_tag = f"{it.zone}{'' if sub == 'both' else sub}"
                if sz_tag not in fert_subzones:
                    fert_subzones.append(sz_tag)
                total_fert = round(total_fert + f_tgt, 2)

            v_need = 2 if sub == "both" else 1
            if sub == "a":
                litres_12[(it.zone - 1) * 2] = w_l
            elif sub == "b":
                litres_12[(it.zone - 1) * 2 + 1] = w_l
            else:
                litres_6[it.zone - 1] = w_l
                litres_12[(it.zone - 1) * 2] = round(w_l * 0.5, 1)
                litres_12[(it.zone - 1) * 2 + 1] = round(w_l * 0.5, 1)

            total_water = round(total_water + w_l, 1)
            in_first_group = opened_valves < max_valves
            opened_valves += v_need
            zone_rows.append({
                "zone": it.zone,
                "subzone": sub,
                "water_mode": it.water_mode,
                "water_target_l": w_l,
                "water_done_l": 0.0,
                "time_target_min": w_min,
                "time_done_min": 0.0,
                "fert_target": f_tgt,
                "fert_done": 0.0,
                "fert_unit": unit,
                "status": "in_progress" if in_first_group else "queued",
            })

        if ftype and total_fert <= 0:
            raise HTTPException(status_code=400, detail="Enter a dose > 0 for at least one zone or choose 'None (Water only)'")

        if any_subzone_split:
            res = await bridge.call_service("esphome", "irrigation_run_subzones", {"litres": litres_12})
        else:
            res = await bridge.call_service("esphome", "irrigation_run_zones", {"litres": litres_6})

        fert_record = None
        has_fert = bool(ftype and total_fert > 0)
        if has_fert:
            bridge.capture_fert_baseline()
            await bridge.call_service(
                "esphome",
                "irrigation_dose",
                {"kg": total_fert, "max_s": body.max_minutes * 60},
            )
            fert_record = db.log_fertigation(
                zones=sorted(fert_zones),
                subzones=fert_subzones,
                fertiliser_type=ftype,
                target_kg=total_fert,
                actual_kg=total_fert if cfg.demo_mode else None,
                water_litres=total_water,
                triggered_by=user["real_username"],
                source=body.source,
                status="started",
                notes=body.notes,
                unit=unit,
            )

        run_mode = "time" if all(r["water_mode"] == "time" for r in zone_rows) else "litres"
        run = db.create_run(
            mode=run_mode,
            zone_items=zone_rows,
            triggered_by=user["real_username"],
            source=body.source,
            has_fertigation=has_fert,
            fertiliser_type=ftype if has_fert else "",
            fert_unit=unit,
            fertigation_log_id=fert_record["id"] if fert_record else None,
            notes=body.notes,
        )

        summary_parts = []
        for r in zone_rows:
            z_tag = f"Z{r['zone']}{'' if r['subzone'] == 'both' else r['subzone']}"
            w_desc = f"{r['time_target_min']:.0f}m" if r["water_mode"] == "time" else f"{r['water_target_l']:.0f}L"
            f_desc = f"+{r['fert_target']}{unit}" if r["fert_target"] > 0 else ""
            summary_parts.append(f"{z_tag}:{w_desc}{f_desc}")
        audit_detail = f"{ftype + ' ' if has_fert else 'Water '}[{', '.join(summary_parts)}]"
        db.log_audit(user["real_username"], user["role"], "run_plan", audit_detail)
        return {"ok": True, "run": run, "record": fert_record, "bridge": res}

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
        live_soil = bridge.snapshot_for_user(user).get("soil", {})
        rec = db.log_soil(
            zone=body.zone,
            source=body.source,
            moisture_pct=body.moisture_pct if body.moisture_pct is not None else live_soil.get("s2108_moisture_pct"),
            temp_c=body.temp_c if body.temp_c is not None else live_soil.get("s2108_temp_c"),
            ec_ds_m=body.ec_ds_m if body.ec_ds_m is not None else live_soil.get("s2108_ec_ds_m"),
            pore_ec_ds_m=body.pore_ec_ds_m if body.pore_ec_ds_m is not None else live_soil.get("s2108_pore_ec_ds_m"),
            logged_by=user["real_username"],
        )
        db.log_audit(user["real_username"], user["role"], "soil_spot_check", f"Tagged S2108 to Zone {body.zone}")
        return {"ok": True, "record": rec}

    @app.post("/api/control/clear-fault")
    async def clear_fault(user: dict[str, Any] = Depends(require_roles("admin"))) -> dict[str, Any]:
        res = await bridge.call_service("script", "irrigation_clear_fault", {})
        db.log_audit(user["real_username"], user["role"], "clear_fault", "Cleared latched controller fault")
        return {"ok": True, "bridge": res}

    @app.post("/api/control/kill-switch")
    async def kill_switch(
        body: KillSwitchReq, user: dict[str, Any] = Depends(require_roles("admin"))
    ) -> dict[str, Any]:
        svc = "turn_on" if body.allowed else "turn_off"
        res = await bridge.call_service("switch", svc, {"entity_id": "switch.pump"})
        db.log_audit(user["real_username"], user["role"], "kill_switch", f"7.5 hp pump allowed={body.allowed}")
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
        db.log_audit(user["real_username"], user["role"], "update_schedule", ", ".join(changes))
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
        db.log_audit(user["real_username"], user["role"], "update_safety", ", ".join(changes))
        return {"ok": True, "changes": changes}

    # ---------- Zone Config, App Settings & Safe UI Preview ----------

    @app.get("/api/zones/config")
    def get_zones_config(user: dict[str, Any] = Depends(get_current_user)) -> dict[str, Any]:
        return {
            "zones": db.get_zone_configs(user["allowed_zones"]),
            "settings": db.get_settings() if user["role"] == "admin" else {},
        }

    @app.patch("/api/zones/config/{zone}")
    def update_zone_config(
        zone: int,
        body: ZoneConfigUpdateReq,
        user: dict[str, Any] = Depends(require_roles("admin")),
    ) -> dict[str, Any]:
        updated = db.update_zone_config(
            zone,
            label=body.label,
            crop=body.crop,
            crop_a=body.crop_a,
            crop_b=body.crop_b,
            soil_sensor_entity=body.soil_sensor_entity,
            dry_pct=body.dry_pct,
            wet_pct=body.wet_pct,
        )
        if not updated:
            raise HTTPException(status_code=404, detail="Zone not found (must be 1-6)")
        db.log_audit(
            user["real_username"],
            user["role"],
            "update_zone_config",
            f"Z{zone}: crop={updated['crop']}, sensor={updated['soil_sensor_entity'] or 'avg'}",
        )
        return {"zone": updated}

    @app.patch("/api/settings/app")
    def update_app_settings(
        body: AppSettingsUpdateReq,
        user: dict[str, Any] = Depends(require_roles("admin")),
    ) -> dict[str, Any]:
        changes: list[str] = []
        if body.s2108_override_hours is not None:
            db.set_setting("s2108_override_hours", str(body.s2108_override_hours))
            changes.append(f"s2108_override_hours={body.s2108_override_hours}")
        if body.weather_entity is not None:
            db.set_setting("weather_entity", body.weather_entity.strip())
            bridge._last_weather_poll_ts = 0.0
            changes.append(f"weather_entity={body.weather_entity.strip() or 'auto'}")
        if body.weather_preview is not None:
            wp = body.weather_preview.strip().lower()
            if wp not in VALID_SKY_SCENES:
                raise HTTPException(status_code=400, detail=f"weather_preview must be one of {VALID_SKY_SCENES}")
            db.set_setting("weather_preview", wp)
            changes.append(f"weather_preview={wp or 'live'}")
        db.log_audit(user["real_username"], user["role"], "update_app_settings", ", ".join(changes))
        return {"ok": True, "settings": db.get_settings()}

    @app.post("/api/preview/run")
    def toggle_preview_run(
        body: PreviewRunReq,
        _: dict[str, Any] = Depends(require_real_admin),
    ) -> dict[str, Any]:
        """Safe visual-only UI preview of an active multi-zone fertigation cycle (never actuates relays)."""
        run = bridge.set_preview_run(body.enabled)
        return {"ok": True, "active": bool(run), "run": run}

    # ---------- Crop Fertigation Schedules, CSV Upload & Advisor ----------

    @app.get("/api/crops/schedules")
    def list_crop_schedules(_: dict[str, Any] = Depends(get_current_user)) -> dict[str, Any]:
        return {"schedules": db.list_crop_schedules()}

    @app.get("/api/crops/schedules/{schedule_id}/csv")
    def download_crop_schedule_csv(
        schedule_id: int, _: dict[str, Any] = Depends(get_current_user)
    ) -> PlainTextResponse:
        sched = db.get_crop_schedule(schedule_id)
        if not sched:
            raise HTTPException(status_code=404, detail="Crop schedule not found")
        csv_body = export_schedule_csv(sched["steps"])
        safe_name = "".join(c if c.isalnum() or c in ("-", "_") else "_" for c in sched["name"]).strip("_") or "schedule"
        return PlainTextResponse(
            content=csv_body,
            media_type="text/csv",
            headers={"Content-Disposition": f'attachment; filename="{safe_name}.csv"'},
        )

    @app.post("/api/crops/schedules", status_code=201)
    def save_crop_schedule(
        body: CropScheduleReq,
        user: dict[str, Any] = Depends(require_roles("admin", "controller")),
    ) -> dict[str, Any]:
        for idx, st in enumerate(body.steps, start=1):
            if st.day_to < st.day_from:
                raise HTTPException(status_code=400, detail=f"Step {idx}: day_to must be >= day_from")
        sched = db.upsert_crop_schedule(
            name=body.name,
            description=body.description,
            steps=[s.model_dump() for s in body.steps],
        )
        db.log_audit(user["real_username"], user["role"], "save_crop_schedule", f"{sched['name']} ({len(sched['steps'])} stages)")
        return {"schedule": sched}

    @app.post("/api/crops/schedules/import-csv", status_code=201)
    def import_crop_schedule_csv(
        body: CropScheduleCsvImportReq,
        user: dict[str, Any] = Depends(require_roles("admin", "controller")),
    ) -> dict[str, Any]:
        try:
            steps = parse_schedule_csv(body.csv_text)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))
        sched = db.upsert_crop_schedule(name=body.name, description=body.description, steps=steps)
        db.log_audit(
            user["real_username"],
            user["role"],
            "import_crop_schedule_csv",
            f"Uploaded CSV '{sched['name']}' ({len(steps)} rows)",
        )
        return {"schedule": sched}

    @app.delete("/api/crops/schedules/{schedule_id}")
    def delete_crop_schedule(
        schedule_id: int,
        user: dict[str, Any] = Depends(require_roles("admin")),
    ) -> dict[str, Any]:
        if not db.delete_crop_schedule(schedule_id):
            raise HTTPException(status_code=404, detail="Crop schedule not found")
        db.log_audit(user["real_username"], user["role"], "delete_crop_schedule", f"Deleted schedule #{schedule_id}")
        return {"ok": True}

    @app.get("/api/crops/plantings")
    def list_plantings(user: dict[str, Any] = Depends(get_current_user)) -> dict[str, Any]:
        return {"plantings": db.list_zone_plantings(user["allowed_zones"])}

    @app.post("/api/crops/plantings", status_code=201)
    def set_planting(
        body: ZonePlantingReq,
        user: dict[str, Any] = Depends(require_roles("admin", "controller")),
    ) -> dict[str, Any]:
        ensure_zones_allowed(user, [body.zone])
        try:
            planting = db.set_zone_planting(
                zone=body.zone,
                subzone=body.subzone,
                schedule_id=body.schedule_id,
                sow_date=body.sow_date,
                variety=body.variety,
                notes=body.notes,
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))
        z_tag = f"Z{body.zone}{'' if body.subzone == 'both' else body.subzone}"
        db.log_audit(
            user["real_username"],
            user["role"],
            "tag_zone_crop",
            f"{z_tag} -> {planting['crop_name']} (sown {body.sow_date})",
        )
        return {"planting": planting}

    @app.post("/api/crops/plantings/batch", status_code=201)
    def set_batch_plantings(
        body: BatchPlantingReq,
        user: dict[str, Any] = Depends(require_roles("admin", "controller")),
    ) -> dict[str, Any]:
        req_zones = sorted({int(s[0]) for s in body.slots if s and s[0].isdigit()})
        ensure_zones_allowed(user, req_zones)
        try:
            plantings = db.set_crop_block_plantings(
                slots=body.slots,
                schedule_id=body.schedule_id,
                sow_date=body.sow_date,
                variety=body.variety,
                notes=body.notes,
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))
        tags = [f"Z{p['zone']}{'' if p['subzone'] == 'both' else p['subzone']}" for p in plantings]
        cname = plantings[0]["crop_name"] if plantings else ""
        db.log_audit(
            user["real_username"],
            user["role"],
            "tag_crop_block",
            f"{', '.join(tags)} -> {cname} (sown {body.sow_date})",
        )
        return {"plantings": plantings}

    @app.delete("/api/crops/plantings/{planting_id}")
    def delete_planting(
        planting_id: int,
        user: dict[str, Any] = Depends(require_roles("admin", "controller")),
    ) -> dict[str, Any]:
        if not db.clear_zone_planting(planting_id):
            raise HTTPException(status_code=404, detail="Planting not found")
        db.log_audit(user["real_username"], user["role"], "clear_zone_crop", f"Cleared planting #{planting_id}")
        return {"ok": True}

    @app.get("/api/crops/suggestions")
    def get_crop_suggestions(
        date: str | None = Query(default=None, pattern=r"^\d{4}-\d{2}-\d{2}$"),
        user: dict[str, Any] = Depends(get_current_user),
    ) -> dict[str, Any]:
        ref_day = dt.date.fromisoformat(date) if date else None
        return db.crop_suggestions(user["allowed_zones"], today=ref_day)

    # ---------- Analytics (Overall Farm & Per Zone, Role/Zone-Scoped) ----------

    @app.get("/api/analytics/summary")
    def analytics_summary(
        days: int = Query(default=30, ge=1, le=365),
        zone: int | None = Query(default=None, ge=1, le=6),
        zones: str | None = Query(default=None, pattern=r"^[1-6](,[1-6])*$"),
        user: dict[str, Any] = Depends(get_current_user),
    ) -> dict[str, Any]:
        zone_filter: int | list[int] | None = None
        if zones:
            parsed = sorted({int(p) for p in zones.split(",") if p})
            ensure_zones_allowed(user, parsed)
            zone_filter = parsed
        elif zone is not None:
            ensure_zones_allowed(user, [zone])
            zone_filter = zone
        allowed = user["allowed_zones"]
        return {
            "days": days,
            "zone_filter": zone_filter,
            "allowed_zones": allowed,
            "water": db.water_analytics(days, allowed, zone_filter),
            "fertigation": db.fertigation_analytics(days, allowed, zone_filter),
            "soil": db.soil_analytics(days, allowed, zone_filter),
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
            item = db.add_fertiliser(body.name, body.description, body.default_unit)
        except sqlite3.IntegrityError:
            raise HTTPException(status_code=409, detail="Fertiliser type already exists")
        db.log_audit(user["real_username"], user["role"], "add_fertiliser", f"{item['name']} ({item['default_unit']})")
        return {"fertiliser": item}

    @app.patch("/api/fertilisers/{fert_id}")
    def update_fertiliser(
        fert_id: int,
        body: FertiliserUpdateReq,
        user: dict[str, Any] = Depends(require_roles("admin")),
    ) -> dict[str, Any]:
        item = db.update_fertiliser(
            fert_id,
            name=body.name,
            description=body.description,
            default_unit=body.default_unit,
            active=body.active,
        )
        if not item:
            raise HTTPException(status_code=404, detail="Fertiliser type not found")
        db.log_audit(user["real_username"], user["role"], "update_fertiliser", f"{item['name']} active={item['active']}")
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
            admin["real_username"],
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
            admin["real_username"],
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
