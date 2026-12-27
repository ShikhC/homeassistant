"""Bridge between the Farm App and Home Assistant REST API:
- Live irrigation hydraulics, valves, and soil telemetry
- Weather & next 3-6 hour forecast (drives animated atmospheric sky + rain-skip)
- Per-zone soil moisture resolution (dedicated sensor > fresh S2108 > farm average)
- Live irrigation (Litres or Time) and multi-zone fertigation progress tracking
- Role/zone-scoped snapshots + optional Admin UI preview simulation (never touches relays)
"""
from __future__ import annotations

import datetime as dt
import logging
import time
from typing import Any

import httpx

from .config import Settings
from .db import ALL_ZONES, FarmDB, parse_iso, utcnow_iso

logger = logging.getLogger("farm_app.ha")

DEFAULT_ZONE_FLOW_M3H = 21.8  # Jain 2 LPH spec per 0.393 ha zone
VALID_SKY_SCENES = ("", "sunny", "partlycloudy", "cloudy", "rain", "storm", "fog", "heat", "clear_night")


def _to_float(val: Any, default: float | None = None) -> float | None:
    try:
        if val in (None, "", "unknown", "unavailable", "nan", "NaN"):
            return default
        return float(val)
    except (TypeError, ValueError):
        return default


def _to_bool(val: Any) -> bool:
    return str(val).lower() in ("on", "true", "1", "yes")


def classify_sky_scene(
    current_condition: str,
    hourly_6h: list[dict[str, Any]],
    current_temp_c: float | None = None,
    hour_local: int | None = None,
) -> str:
    """Choose atmospheric background scene based primarily on the next 3-6 hours of forecast."""
    conds = [str(h.get("condition", "")).lower() for h in (hourly_6h or [])[:6]]
    if not conds and current_condition:
        conds = [current_condition.lower()]

    precip_sum = sum(float(h.get("precipitation") or 0.0) for h in (hourly_6h or [])[:6])
    max_prob = max((float(h.get("precipitation_probability") or 0.0) for h in (hourly_6h or [])[:6]), default=0.0)

    if any(c in ("lightning", "lightning-rainy", "hail") for c in conds):
        return "storm"
    if any(c in ("rainy", "pouring") for c in conds) or precip_sum >= 0.5 or max_prob >= 55:
        return "rain"
    if any(c == "fog" for c in conds) or current_condition.lower() == "fog":
        return "fog"
    if current_temp_c is not None and current_temp_c >= 38.0 and any(c in ("sunny", "clear-night", "partlycloudy") for c in conds):
        return "heat"
    if any(c in ("cloudy", "windy", "windy-variant") for c in conds):
        return "cloudy"
    if any(c == "partlycloudy" for c in conds):
        return "partlycloudy"

    cur = (current_condition or "").lower()
    if cur == "clear-night":
        return "clear_night"
    if hour_local is not None and (hour_local < 6 or hour_local >= 19):
        return "clear_night"
    return "sunny"


class HABridge:
    def __init__(self, settings: Settings, db: FarmDB) -> None:
        self.settings = settings
        self.db = db
        self.connected: bool = False
        self.last_error: str = ""
        self.last_poll_ts: float = 0.0
        self._last_weather_poll_ts: float = 0.0
        self._last_water_total_m3: float | None = None
        self._last_s2108_sig: str | None = None
        self._last_ms01_log_ts: float = 0.0
        self._latest_ha_by_id: dict[str, dict[str, Any]] = {}
        self._fert_tank_baseline_kg: float | None = None

        # Admin-only UI preview simulation (never actuates any real relay/pump)
        self._preview_run: dict[str, Any] | None = None

        self._weather: dict[str, Any] = self._make_demo_weather()
        self._snapshot: dict[str, Any] = self._make_demo_snapshot()

    def _make_demo_weather(self) -> dict[str, Any]:
        now = dt.datetime.now(dt.timezone.utc)
        hourly = []
        demo_slots = [
            ("partlycloudy", 24.5, 62, 0.0, 15),
            ("cloudy", 24.0, 66, 0.0, 30),
            ("rainy", 22.8, 76, 1.4, 65),
            ("rainy", 22.1, 80, 2.2, 75),
            ("cloudy", 21.5, 78, 0.3, 40),
            ("partlycloudy", 21.0, 72, 0.0, 20),
        ]
        for idx, (cond, temp, hum, mm, prob) in enumerate(demo_slots, start=1):
            t = (now + dt.timedelta(hours=idx)).replace(minute=0, second=0)
            hourly.append({
                "datetime": t.isoformat(timespec="seconds"),
                "condition": cond,
                "temperature": temp,
                "humidity": hum,
                "precipitation": mm,
                "precipitation_probability": prob,
            })
        daily = [
            {"datetime": now.date().isoformat(), "condition": "rainy", "templow": 16.0, "temperature": 25.5, "precipitation": 3.9},
            {"datetime": (now + dt.timedelta(days=1)).date().isoformat(), "condition": "sunny", "templow": 15.0, "temperature": 27.0, "precipitation": 0.0},
            {"datetime": (now + dt.timedelta(days=2)).date().isoformat(), "condition": "partlycloudy", "templow": 16.0, "temperature": 28.0, "precipitation": 0.4},
        ]
        return {
            "entity_id": "demo_weather",
            "available": True,
            "condition": "partlycloudy",
            "temperature_c": 24.5,
            "humidity_pct": 62,
            "wind_kmh": 11.2,
            "rain_next_6h_mm": 3.9,
            "rain_today_mm": 3.9,
            "rain_skip_active": False,
            "sky_scene": classify_sky_scene("partlycloudy", hourly, 24.5),
            "preview_override": "",
            "hourly": hourly,
            "daily": daily,
        }

    def _make_demo_snapshot(self) -> dict[str, Any]:
        return {
            "mode": "demo" if self.settings.demo_mode else "ha",
            "ha_connected": False,
            "ha_url": self.settings.ha_url or "(demo mode — set HA_URL & HA_TOKEN to connect)",
            "state": "idle",
            "fault": "none",
            "last_event": "Farm ready",
            "last_rejected_command": "",
            "grid_ok": True,
            "auto_sel": True,
            "pump_running": False,
            "tripped": False,
            "filter_needs_cleaning": False,
            "kill_switch_allowed": True,
            "p1_bar": 1.24,
            "p2_bar": 1.19,
            "filter_dp_bar": 0.05,
            "flow_m3h": 0.0,
            "water_today_m3": 14.8,
            "water_total_m3": 124.5,
            "daily_target_l": 14400.0,
            "tank_kg": 86.4,
            "fert_valve": False,
            "zones": {
                str(z): {
                    "valve": False,
                    "valve_a": False,
                    "valve_b": False,
                    "owed_l": 0.0,
                    "owed_a_l": 0.0,
                    "owed_b_l": 0.0,
                    "expected_flow_m3h": DEFAULT_ZONE_FLOW_M3H,
                }
                for z in ALL_ZONES
            },
            "soil": {
                "ms01_moisture_pct": 33.4,
                "s2108_zone": 1,
                "s2108_temp_c": 21.8,
                "s2108_moisture_pct": 31.2,
                "s2108_ec_ds_m": 0.92,
                "s2108_pore_ec_ds_m": 1.34,
            },
            "schedule": {
                "enabled": True,
                "start_time": "05:30:00",
                "rain_skip_mm": 10.0,
                "skipped_today": False,
                "season_factor": 0.55,
                "peak_litres": {str(z): 18000 for z in ALL_ZONES},
            },
            "safety": {
                "zones_at_once": 2,
                "overpressure_trip_bar": 3.2,
                "burst_low_pressure_bar": 0.5,
                "no_flow_trip_s": 20,
                "resume_delay_s": 180,
                "auto_resume_blocked": False,
                "fallback_enabled": True,
                "fallback_litres": 2000,
            },
        }

    def _headers(self) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {self.settings.ha_token}",
            "Content-Type": "application/json",
        }

    # ---------- Polling ----------

    async def poll_once(self) -> dict[str, Any]:
        if not self.settings.ha_url or not self.settings.ha_token:
            self.connected = False
            self._snapshot["mode"] = "demo"
            self._snapshot["ha_connected"] = False
            self._sync_demo_active_run()
            return self._snapshot

        url = f"{self.settings.ha_url.rstrip('/')}/api/states"
        try:
            async with httpx.AsyncClient(timeout=8.0) as client:
                resp = await client.get(url, headers=self._headers())
                resp.raise_for_status()
                states_list = resp.json()
                by_id = {s["entity_id"]: s for s in states_list}
                self._latest_ha_by_id = by_id
                self._ingest_ha_states(by_id)
                self.connected = True
                self.last_error = ""
                self.last_poll_ts = time.time()

                now_ts = time.time()
                if (now_ts - self._last_weather_poll_ts) >= 600 or not self._weather.get("entity_id") or self._weather.get("entity_id") == "demo_weather":
                    await self._poll_weather(client, by_id)
                    self._last_weather_poll_ts = now_ts

                await self._sync_live_active_run(client)
        except Exception as exc:
            self.connected = False
            self.last_error = str(exc)
            self._snapshot["ha_connected"] = False
            self._snapshot["ha_error"] = self.last_error
            logger.warning("HA poll failed: %s", exc)
        return self._snapshot

    async def _poll_weather(self, client: httpx.AsyncClient, by_id: dict[str, dict[str, Any]]) -> None:
        cfg_wx = self.db.get_setting("weather_entity", "").strip()
        ha_wx = (by_id.get("input_text.irrigation_weather_entity") or {}).get("state", "").strip()
        if ha_wx in ("unknown", "unavailable"):
            ha_wx = ""

        wx_eid = ""
        for cand in (cfg_wx, ha_wx, "weather.home", "weather.forecast_home"):
            if cand and cand in by_id:
                wx_eid = cand
                break
        if not wx_eid:
            for eid in sorted(by_id):
                if eid.startswith("weather."):
                    wx_eid = eid
                    break
        if not wx_eid:
            self._weather["available"] = False
            return

        entity = by_id[wx_eid]
        attrs = entity.get("attributes") or {}
        condition = str(entity.get("state") or "sunny")
        temp_c = _to_float(attrs.get("temperature"))
        hum_pct = _to_float(attrs.get("humidity"))
        wind_kmh = _to_float(attrs.get("wind_speed"))

        hourly: list[dict[str, Any]] = []
        daily: list[dict[str, Any]] = []
        for ftype in ("hourly", "daily"):
            try:
                f_url = f"{self.settings.ha_url.rstrip('/')}/api/services/weather/get_forecasts?return_response=true"
                r = await client.post(
                    f_url,
                    headers=self._headers(),
                    json={"entity_id": wx_eid, "type": ftype},
                    timeout=8.0,
                )
                if r.status_code == 200:
                    payload = r.json()
                    sr = payload.get("service_response") if isinstance(payload, dict) else None
                    if not isinstance(sr, dict):
                        sr = payload if isinstance(payload, dict) else {}
                    fc = (sr.get(wx_eid) or {}).get("forecast") or []
                    if ftype == "hourly":
                        hourly = fc[:8]
                    else:
                        daily = fc[:5]
            except Exception as exc:
                logger.debug("Weather forecast (%s) fetch skipped: %s", ftype, exc)

        rain_6h = round(sum(float(h.get("precipitation") or 0.0) for h in hourly[:6]), 1)
        rain_today = round(float((daily[0].get("precipitation") if daily else None) or rain_6h), 1)
        skipped_today = _to_bool((by_id.get("input_boolean.irrigation_skipped_today") or {}).get("state"))

        scene = classify_sky_scene(condition, hourly[:6], temp_c, dt.datetime.now().hour)
        self._weather = {
            "entity_id": wx_eid,
            "available": True,
            "condition": condition,
            "temperature_c": temp_c,
            "humidity_pct": hum_pct,
            "wind_kmh": wind_kmh,
            "rain_next_6h_mm": rain_6h,
            "rain_today_mm": rain_today,
            "rain_skip_active": skipped_today,
            "sky_scene": scene,
            "preview_override": "",
            "hourly": hourly[:6],
            "daily": daily[:4],
        }

    def _ingest_ha_states(self, by_id: dict[str, dict[str, Any]]) -> None:
        def st(eid: str, default: Any = None) -> Any:
            return by_id[eid]["state"] if eid in by_id else default

        p1 = _to_float(st("sensor.irrigation_pressure_before_filter"))
        p2 = _to_float(st("sensor.irrigation_pressure_after_filter"))
        dp = round(p1 - p2, 2) if (p1 is not None and p2 is not None) else None

        zones: dict[str, dict[str, Any]] = {}
        open_zones: list[int] = []
        for z in ALL_ZONES:
            is_open = _to_bool(st(f"binary_sensor.irrigation_zone_{z}_valve"))
            va = _to_bool(st(f"binary_sensor.irrigation_zone_{z}a_valve", "on" if is_open else "off"))
            vb = _to_bool(st(f"binary_sensor.irrigation_zone_{z}b_valve", "on" if is_open else "off"))
            owed_tot = _to_float(st(f"sensor.irrigation_zone_{z}_water_owed"), 0.0) or 0.0
            owed_a = _to_float(st(f"sensor.irrigation_zone_{z}a_water_owed"), owed_tot * 0.5) or 0.0
            owed_b = _to_float(st(f"sensor.irrigation_zone_{z}b_water_owed"), owed_tot * 0.5) or 0.0
            if is_open or va or vb:
                open_zones.append(z)
            zones[str(z)] = {
                "valve": is_open or va or vb,
                "valve_a": va,
                "valve_b": vb,
                "owed_l": owed_tot,
                "owed_a_l": owed_a,
                "owed_b_l": owed_b,
                "expected_flow_m3h": _to_float(st(f"number.irrigation_zone_{z}_expected_flow"), DEFAULT_ZONE_FLOW_M3H) or DEFAULT_ZONE_FLOW_M3H,
            }

        water_total_m3 = _to_float(st("sensor.irrigation_water_total"))
        if water_total_m3 is not None:
            if self._last_water_total_m3 is not None and water_total_m3 > self._last_water_total_m3:
                delta_l = round((water_total_m3 - self._last_water_total_m3) * 1000.0, 2)
                if 0 < delta_l < 50000 and open_zones:
                    share = delta_l / len(open_zones)
                    for z in open_zones:
                        self.db.log_water(z, share, source="meter")
            self._last_water_total_m3 = water_total_m3

        soil_eid = st("input_text.irrigation_soil_entity", "")
        ms01_m = _to_float(st(soil_eid)) if soil_eid else None
        now = time.time()
        if ms01_m is not None and (now - self._last_ms01_log_ts) >= 900:
            self.db.log_soil(zone=0, source="ms01", moisture_pct=ms01_m, logged_by="ha_poll")
            self._last_ms01_log_ts = now

        s2108_zone_raw = st("input_select.s2108_zone", "1")
        try:
            s2108_zone = int(str(s2108_zone_raw).replace("Zone", "").strip())
        except ValueError:
            s2108_zone = 1
        s_temp = _to_float(st("sensor.s2108_soil_temperature"))
        s_moist = _to_float(st("sensor.s2108_soil_moisture"))
        s_ec = _to_float(st("sensor.s2108_soil_ec"))
        s_pec = _to_float(st("sensor.s2108_pore_ec"))
        if any(v is not None for v in (s_temp, s_moist, s_ec)):
            sig = f"{s2108_zone}|{s_temp}|{s_moist}|{s_ec}|{by_id.get('sensor.s2108_soil_moisture', {}).get('last_updated', '')}"
            if sig != self._last_s2108_sig:
                self.db.log_soil(
                    zone=s2108_zone,
                    source="s2108",
                    moisture_pct=s_moist,
                    temp_c=s_temp,
                    ec_ds_m=s_ec,
                    pore_ec_ds_m=s_pec,
                    logged_by="s2108_mqtt",
                )
                self._last_s2108_sig = sig

        self._snapshot = {
            "mode": "ha",
            "ha_connected": True,
            "ha_url": self.settings.ha_url,
            "state": st("sensor.irrigation_state", "unknown"),
            "fault": st("sensor.irrigation_fault", "none"),
            "last_event": st("sensor.irrigation_last_event", ""),
            "last_rejected_command": st("sensor.irrigation_last_rejected_command", ""),
            "grid_ok": _to_bool(st("binary_sensor.irrigation_3_phase_ok")),
            "auto_sel": _to_bool(st("binary_sensor.irrigation_selector_in_auto")),
            "pump_running": _to_bool(st("binary_sensor.irrigation_pump_running")),
            "tripped": _to_bool(st("binary_sensor.irrigation_overload_or_e_stop_tripped")),
            "filter_needs_cleaning": _to_bool(st("binary_sensor.irrigation_filter_needs_cleaning")),
            "kill_switch_allowed": _to_bool(st("switch.pump", "on")),
            "p1_bar": p1,
            "p2_bar": p2,
            "filter_dp_bar": dp,
            "flow_m3h": _to_float(st("sensor.irrigation_water_flow"), 0.0),
            "water_today_m3": _to_float(st("sensor.irrigation_water_today"), 0.0),
            "water_total_m3": water_total_m3,
            "daily_target_l": _to_float(st("sensor.irrigation_daily_target"), 0.0),
            "tank_kg": _to_float(st("sensor.irrigation_screen_fertiliser_tank_weight")),
            "fert_valve": _to_bool(st("binary_sensor.irrigation_fertigation_valve")),
            "zones": zones,
            "soil": {
                "ms01_moisture_pct": ms01_m,
                "s2108_zone": s2108_zone,
                "s2108_temp_c": s_temp,
                "s2108_moisture_pct": s_moist,
                "s2108_ec_ds_m": s_ec,
                "s2108_pore_ec_ds_m": s_pec,
            },
            "schedule": {
                "enabled": _to_bool(st("input_boolean.irrigation_schedule")),
                "start_time": st("input_datetime.irrigation_start_time", "05:30:00"),
                "rain_skip_mm": _to_float(st("input_number.irrigation_rain_skip_mm"), 10.0),
                "skipped_today": _to_bool(st("input_boolean.irrigation_skipped_today")),
                "season_factor": _to_float(st("sensor.irrigation_season_factor"), 1.0),
                "peak_litres": {
                    str(z): _to_float(st(f"input_number.irrigation_z{z}_peak_litres"), 0.0)
                    for z in ALL_ZONES
                },
            },
            "safety": {
                "zones_at_once": int(_to_float(st("number.irrigation_zones_at_once"), 1) or 1),
                "overpressure_trip_bar": _to_float(st("number.irrigation_overpressure_trip"), 3.2),
                "burst_low_pressure_bar": _to_float(st("number.irrigation_burst_low_pressure"), 0.5),
                "no_flow_trip_s": int(_to_float(st("number.irrigation_no_flow_trip_after"), 20) or 20),
                "resume_delay_s": int(_to_float(st("number.irrigation_resume_after_grid_stable"), 180) or 180),
                "auto_resume_blocked": _to_bool(st("switch.irrigation_block_automatic_resume")),
                "fallback_enabled": _to_bool(st("switch.irrigation_fallback_schedule_enabled")),
                "fallback_litres": _to_float(st("number.irrigation_fallback_litres_per_zone"), 0.0),
            },
        }

    # ---------- Live Run & Fertigation Progress Engine ----------

    async def _sync_live_active_run(self, client: httpx.AsyncClient) -> None:
        st_name = str(self._snapshot.get("state") or "").lower()
        zones_snap = self._snapshot.get("zones") or {}
        open_zones = [int(k) for k, v in zones_snap.items() if v.get("valve")]
        owed_zones = [int(k) for k, v in zones_snap.items() if float(v.get("owed_l") or 0) > 0.5]

        run = self.db.get_active_run()

        # Auto-discover externally triggered run (HA daily schedule or M5Stack Tough)
        if not run and (open_zones or (st_name == "running" and owed_zones)):
            target_zs = sorted(set(open_zones) | set(owed_zones))
            items = []
            for z in target_zs:
                owed = float(zones_snap[str(z)].get("owed_l") or 0.0)
                items.append({
                    "zone": z,
                    "water_target_l": max(owed, 100.0),
                    "water_done_l": 0.0,
                    "status": "in_progress" if z in open_zones else "queued",
                })
            self.db.create_run(
                mode="litres",
                zone_items=items,
                triggered_by="schedule_or_tough",
                source="ha",
                has_fertigation=bool(self._snapshot.get("fert_valve")),
                notes="Auto-detected active controller run",
            )
            self._preview_run = None
            return

        if not run:
            return

        # Real run overrides any UI preview
        self._preview_run = None

        if st_name == "fault":
            self.db.finish_active_runs(status="fault")
            return

        now_dt = dt.datetime.now(dt.timezone.utc)
        now_iso = utcnow_iso()
        all_done = True
        time_run_finished = False

        tank_kg = self._snapshot.get("tank_kg")
        fert_used_total: float | None = None
        if run["has_fertigation"] and tank_kg is not None and self._fert_tank_baseline_kg is not None:
            fert_used_total = max(0.0, round(self._fert_tank_baseline_kg - float(tank_kg), 2))

        for item in run["zones"]:
            z = int(item["zone"])
            sub = str(item.get("subzone") or "both").lower()
            z_live = zones_snap.get(str(z), {})
            if sub == "a":
                is_open = bool(z_live.get("valve_a", z_live.get("valve")))
                owed_l = float(z_live.get("owed_a_l", z_live.get("owed_l") or 0.0))
            elif sub == "b":
                is_open = bool(z_live.get("valve_b", z_live.get("valve")))
                owed_l = float(z_live.get("owed_b_l", z_live.get("owed_l") or 0.0))
            else:
                is_open = bool(z_live.get("valve"))
                owed_l = float(z_live.get("owed_l") or 0.0)
            w_target = float(item["water_target_l"] or 0.0)
            t_target = float(item["time_target_min"] or 0.0)
            f_target = float(item["fert_target"] or 0.0)
            cur_status = item["status"]

            if cur_status == "done":
                continue

            if is_open:
                started_at = item["started_at"] or now_iso
                s_dt = parse_iso(started_at) or now_dt
                elapsed_min = round(max(0.0, (now_dt - s_dt).total_seconds() / 60.0), 2)
                w_done = round(max(float(item["water_done_l"]), max(0.0, w_target - owed_l)), 1) if w_target > 0 else float(item["water_done_l"])
                item_mode = str(item.get("water_mode") or run["mode"] or "litres")
                frac = (elapsed_min / t_target) if (item_mode == "time" and t_target > 0) else ((w_done / w_target) if w_target > 0 else 0.0)
                frac = max(0.0, min(1.0, frac))
                if f_target > 0:
                    f_done = round(min(f_target, fert_used_total if fert_used_total is not None else f_target * frac), 2)
                else:
                    f_done = 0.0

                done_now = (item_mode == "time" and t_target > 0 and elapsed_min >= t_target) or (
                    item_mode == "litres" and w_target > 0 and owed_l <= 0.5 and w_done >= w_target * 0.95
                )
                self.db.update_run_zone_item(
                    item["id"],
                    water_done_l=w_target if done_now else w_done,
                    time_done_min=t_target if done_now else elapsed_min,
                    fert_done=f_target if done_now else f_done,
                    status="done" if done_now else "in_progress",
                    started_at=started_at,
                    ended_at=now_iso if done_now else None,
                )
                if not done_now:
                    all_done = False
                elif item_mode == "time":
                    time_run_finished = True
            elif cur_status == "in_progress" and owed_l <= 0.5:
                self.db.update_run_zone_item(
                    item["id"],
                    water_done_l=w_target or item["water_done_l"],
                    time_done_min=t_target or item["time_done_min"],
                    fert_done=f_target or item["fert_done"],
                    status="done",
                    ended_at=now_iso,
                )
            else:
                all_done = False

        if all_done or (st_name == "idle" and not open_zones and not owed_zones):
            # If time-based run hit its target while valves still open, stop pump cleanly
            if time_run_finished and open_zones:
                try:
                    await client.post(
                        f"{self.settings.ha_url.rstrip('/')}/api/services/script/irrigation_stop_all",
                        headers=self._headers(),
                        json={},
                        timeout=8.0,
                    )
                except Exception as exc:
                    logger.warning("Time-based auto-stop failed: %s", exc)
            self.db.finish_active_runs(status="completed")
            if run.get("fertigation_log_id"):
                updated = self.db.get_run_by_id(run["id"])
                if updated:
                    total_actual = round(sum(float(z["fert_done"] or 0) for z in updated["zones"]), 2)
                    self.db.complete_fertigation(int(run["fertigation_log_id"]), total_actual, "completed")
            self._fert_tank_baseline_kg = None

    def _sync_demo_active_run(self) -> None:
        run = self.db.get_active_run()
        if not run:
            return
        now_dt = dt.datetime.now(dt.timezone.utc)
        now_iso = utcnow_iso()
        in_prog = [z for z in run["zones"] if z["status"] == "in_progress"]
        queued = [z for z in run["zones"] if z["status"] == "queued"]
        if not in_prog and queued:
            first = queued[0]
            self.db.update_run_zone_item(first["id"], status="in_progress", started_at=now_iso)
            in_prog = [first]
        all_done = True
        for item in run["zones"]:
            if item["status"] == "done":
                continue
            if item["status"] == "in_progress":
                s_dt = parse_iso(item["started_at"]) or now_dt
                elapsed_min = round(max(0.0, (now_dt - s_dt).total_seconds() / 60.0), 2)
                w_target = float(item["water_target_l"] or 0.0)
                t_target = float(item["time_target_min"] or 0.0)
                f_target = float(item["fert_target"] or 0.0)
                # Demo runs progress nicely so you can see bottom-to-top filling live
                sim_duration_min = max(0.5, min(t_target if t_target > 0 else 2.0, 2.0))
                frac = min(1.0, elapsed_min / sim_duration_min)
                w_done = round(w_target * frac, 1)
                t_done = round((t_target or sim_duration_min) * frac, 2)
                f_done = round(f_target * frac, 2)
                done_now = frac >= 1.0
                self.db.update_run_zone_item(
                    item["id"],
                    water_done_l=w_target if done_now else w_done,
                    time_done_min=t_target if done_now else t_done,
                    fert_done=f_target if done_now else f_done,
                    status="done" if done_now else "in_progress",
                    ended_at=now_iso if done_now else None,
                )
                self._snapshot["zones"][str(item["zone"])]["valve"] = not done_now
                self._snapshot["zones"][str(item["zone"])]["owed_l"] = max(0.0, round(w_target - w_done, 1))
                if not done_now:
                    all_done = False
            else:
                all_done = False
        if all_done:
            self.db.finish_active_runs(status="completed")
            self._snapshot["state"] = "idle"
            self._snapshot["pump_running"] = False
            self._snapshot["fert_valve"] = False
            self._snapshot["flow_m3h"] = 0.0

    # ---------- Per-Zone Soil Resolution ----------

    def resolve_zone_soil(self) -> dict[str, Any]:
        """Resolve moisture % per zone: dedicated HA sensor > fresh S2108 > farm average."""
        configs = self.db.get_zone_configs()
        override_hours = float(self.db.get_setting("s2108_override_hours", "48") or 48.0)
        latest_db = self.db.latest_soil_per_zone()
        water_today = self.db.water_today_per_zone()
        last_fert = self.db.latest_fertigation_per_zone()
        ms01_pct = self._snapshot.get("soil", {}).get("ms01_moisture_pct")

        direct_values: list[float] = []
        if ms01_pct is not None:
            direct_values.append(float(ms01_pct))

        per_zone: dict[str, dict[str, Any]] = {}
        for z in ALL_ZONES:
            zk = str(z)
            cfg = configs.get(zk, {"zone": z, "label": f"Zone {z}", "crop": "Vegetables", "area_ha": 0.393, "soil_sensor_entity": "", "dry_pct": 22.0, "wet_pct": 50.0})
            eid = (cfg.get("soil_sensor_entity") or "").strip()
            db_rec = latest_db.get(z)

            moisture: float | None = None
            source = "farm_avg"
            is_override = False
            age_hours: float | None = None
            temp_c = db_rec.get("temp_c") if db_rec else None
            ec_ds_m = db_rec.get("ec_ds_m") if db_rec else None
            pore_ec_ds_m = db_rec.get("pore_ec_ds_m") if db_rec else None

            # Priority 1: Dedicated HA soil moisture entity mapped to this zone
            if eid and eid in self._latest_ha_by_id:
                ha_val = _to_float(self._latest_ha_by_id[eid].get("state"))
                if ha_val is not None:
                    moisture = round(ha_val, 1)
                    source = "zone_sensor"
                    is_override = True
                    age_hours = 0.0
                    direct_values.append(moisture)

            # Priority 2: Fresh S2108 / spot-check reading within override window
            if moisture is None and db_rec and db_rec.get("moisture_pct") is not None:
                rec_age = float(db_rec.get("age_hours", 9999.0))
                if rec_age <= override_hours:
                    moisture = round(float(db_rec["moisture_pct"]), 1)
                    source = str(db_rec.get("source") or "s2108")
                    is_override = True
                    age_hours = rec_age
                    direct_values.append(moisture)

            lf = last_fert.get(z)
            crop_a = cfg.get("crop_a") if cfg.get("crop_a") is not None else cfg["crop"]
            crop_b = cfg.get("crop_b") if cfg.get("crop_b") is not None else cfg["crop"]
            per_zone[zk] = {
                "zone": z,
                "label": cfg["label"],
                "crop": cfg["crop"],
                "crop_a": crop_a,
                "crop_b": crop_b,
                "area_ha": cfg["area_ha"],
                "area_acres": round(float(cfg["area_ha"]) * 2.47105, 2),
                "soil_sensor_entity": eid,
                "dry_pct": cfg["dry_pct"],
                "wet_pct": cfg["wet_pct"],
                "moisture_pct": moisture,
                "source": source,
                "is_override": is_override,
                "age_hours": age_hours,
                "temp_c": temp_c,
                "ec_ds_m": ec_ds_m,
                "pore_ec_ds_m": pore_ec_ds_m,
                "water_today_l": water_today.get(z, 0.0),
                "last_fertigation": {
                    "fertiliser_type": lf["fertiliser_type"],
                    "target_kg": lf["target_kg"],
                    "actual_kg": lf["actual_kg"],
                    "unit": lf.get("unit", "kg"),
                    "ts": lf["ts"],
                } if lf else None,
            }

        farm_avg = round(sum(direct_values) / len(direct_values), 1) if direct_values else None
        for z in ALL_ZONES:
            item = per_zone[str(z)]
            if item["moisture_pct"] is None:
                item["moisture_pct"] = farm_avg
                item["source"] = "farm_avg"
                item["is_override"] = False

        return {
            "farm_avg_moisture_pct": farm_avg,
            "s2108_override_hours": override_hours,
            "zones": per_zone,
        }

    # ---------- Admin UI Preview Simulation (Safe: zero relay calls) ----------

    def set_preview_run(self, enabled: bool) -> dict[str, Any] | None:
        if not enabled:
            self._preview_run = None
            return None
        now = utcnow_iso()
        # Narrative preview: 1 nutrient (NPK 19-19-19), mix of whole zones + individual a/b subzones + water-only
        self._preview_run = {
            "id": 0,
            "is_preview": True,
            "started_at": now,
            "ended_at": None,
            "mode": "litres",
            "has_fertigation": True,
            "fertiliser_type": "NPK 19-19-19",
            "fert_unit": "kg",
            "triggered_by": "preview",
            "source": "preview",
            "status": "running",
            "notes": "Simulated whole-zone & subzone run preview (no relays switched)",
            "zones": [
                {"zone": 1, "subzone": "both", "seq_order": 0, "water_mode": "litres", "water_target_l": 2500.0, "water_done_l": 2500.0, "time_target_min": 6.9, "time_done_min": 6.9, "fert_target": 5.0, "fert_done": 5.0, "fert_unit": "kg", "status": "done"},
                {"zone": 2, "subzone": "a", "seq_order": 1, "water_mode": "litres", "water_target_l": 1200.0, "water_done_l": 1200.0, "time_target_min": 6.6, "time_done_min": 6.6, "fert_target": 2.5, "fert_done": 2.5, "fert_unit": "kg", "status": "done"},
                {"zone": 4, "subzone": "b", "seq_order": 2, "water_mode": "time", "water_target_l": 1817.0, "water_done_l": 1090.0, "time_target_min": 10.0, "time_done_min": 6.0, "fert_target": 3.0, "fert_done": 1.8, "fert_unit": "kg", "status": "in_progress"},
                {"zone": 6, "subzone": "both", "seq_order": 3, "water_mode": "litres", "water_target_l": 1800.0, "water_done_l": 0.0, "time_target_min": 5.0, "time_done_min": 0.0, "fert_target": 0.0, "fert_done": 0.0, "fert_unit": "kg", "status": "queued"},
            ],
        }
        return self._preview_run

    # ---------- Enriched Role/Zone-Scoped Snapshot ----------

    def _enrich_run_for_zones(self, run: dict[str, Any] | None, allowed: set[int]) -> dict[str, Any] | None:
        if not run:
            return None
        vis_zones = []
        for item in run["zones"]:
            if int(item["zone"]) not in allowed:
                continue
            w_t = float(item.get("water_target_l") or 0.0)
            w_d = float(item.get("water_done_l") or 0.0)
            t_t = float(item.get("time_target_min") or 0.0)
            t_d = float(item.get("time_done_min") or 0.0)
            f_t = float(item.get("fert_target") or 0.0)
            f_d = float(item.get("fert_done") or 0.0)

            item_mode = str(item.get("water_mode") or run["mode"] or "litres")
            if item["status"] == "done":
                pct = 100.0
            elif item["status"] == "queued":
                pct = 0.0
            elif item_mode == "time" and t_t > 0:
                pct = min(100.0, round((t_d / t_t) * 100.0, 1))
            elif w_t > 0:
                pct = min(100.0, round((w_d / w_t) * 100.0, 1))
            elif f_t > 0:
                pct = min(100.0, round((f_d / f_t) * 100.0, 1))
            else:
                pct = 0.0

            # ETA in minutes
            if item["status"] == "done":
                eta_min = 0.0
            elif item_mode == "time" and t_t > 0:
                eta_min = round(max(0.0, t_t - t_d), 1)
            else:
                sub = str(item.get("subzone") or "both").lower()
                flow_m3h = float(self._snapshot["zones"].get(str(item["zone"]), {}).get("expected_flow_m3h") or DEFAULT_ZONE_FLOW_M3H)
                if sub in ("a", "b"):
                    flow_m3h *= 0.5
                rem_l = max(0.0, w_t - w_d)
                eta_min = round((rem_l / max(flow_m3h * 1000.0, 1.0)) * 60.0, 1)

            enriched = dict(item)
            enriched["subzone"] = str(item.get("subzone") or "both").lower()
            enriched["water_mode"] = item_mode
            enriched["progress_pct"] = pct
            enriched["eta_min"] = eta_min
            vis_zones.append(enriched)

        if not vis_zones:
            return None

        out = dict(run)
        out["zones"] = vis_zones
        out["total_water_target_l"] = round(sum(float(z["water_target_l"] or 0) for z in vis_zones), 1)
        out["total_water_done_l"] = round(sum(float(z["water_done_l"] or 0) for z in vis_zones), 1)
        out["total_fert_target"] = round(sum(float(z["fert_target"] or 0) for z in vis_zones), 2)
        out["total_fert_done"] = round(sum(float(z["fert_done"] or 0) for z in vis_zones), 2)
        out["overall_progress_pct"] = round(sum(z["progress_pct"] for z in vis_zones) / len(vis_zones), 1)
        out["eta_min"] = round(sum(z["eta_min"] for z in vis_zones), 1)
        return out

    def snapshot_for_user(self, user: dict[str, Any]) -> dict[str, Any]:
        snap = dict(self._snapshot)
        allowed = set(user["allowed_zones"])
        snap["zones"] = {k: v for k, v in self._snapshot["zones"].items() if int(k) in allowed}

        # Weather with optional Admin sky preview override
        wx = dict(self._weather)
        preview_sky = self.db.get_setting("weather_preview", "").strip().lower()
        if preview_sky and preview_sky in VALID_SKY_SCENES:
            wx["sky_scene"] = preview_sky
            wx["preview_override"] = preview_sky
        else:
            wx["preview_override"] = ""
        snap["weather"] = wx

        # Resolved per-zone soil moisture (filtered to allowed zones)
        soil_res = self.resolve_zone_soil()
        snap["farm_avg_moisture_pct"] = soil_res["farm_avg_moisture_pct"]
        snap["s2108_override_hours"] = soil_res["s2108_override_hours"]
        snap["zone_soil"] = {k: v for k, v in soil_res["zones"].items() if int(k) in allowed}

        # Active run (real run takes precedence over UI preview simulation)
        raw_run = self.db.get_active_run() or self._preview_run
        active_run = self._enrich_run_for_zones(raw_run, allowed)
        snap["active_run"] = active_run
        snap["preview_run_active"] = bool(self._preview_run and not self.db.get_active_run())

        last_done = self._enrich_run_for_zones(self.db.get_last_completed_run(), allowed)
        snap["last_run"] = last_done
        snap["crop_advisor"] = self.db.crop_suggestions(sorted(allowed))

        if active_run and active_run.get("is_preview"):
            snap["state"] = "running"

        if user["role"] == "viewer":
            snap.pop("safety", None)
            snap.pop("schedule", None)
        elif user["role"] == "caretaker":
            snap.pop("safety", None)
        return snap

    # ---------- Service Calls ----------

    def zone_expected_flow_m3h(self, zone: int) -> float:
        val = float(self._snapshot["zones"].get(str(zone), {}).get("expected_flow_m3h") or 0.0)
        return val if val > 0.5 else DEFAULT_ZONE_FLOW_M3H

    def capture_fert_baseline(self) -> None:
        tk = self._snapshot.get("tank_kg")
        self._fert_tank_baseline_kg = float(tk) if tk is not None else None

    async def call_service(self, domain: str, service: str, data: dict[str, Any] | None = None) -> dict[str, Any]:
        payload = data or {}
        if not self.settings.ha_url or not self.settings.ha_token:
            return self._handle_demo_service(domain, service, payload)

        url = f"{self.settings.ha_url.rstrip('/')}/api/services/{domain}/{service}"
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.post(url, headers=self._headers(), json=payload)
            resp.raise_for_status()
            return {"ok": True, "mode": "ha"}

    def _handle_demo_service(self, domain: str, service: str, data: dict[str, Any]) -> dict[str, Any]:
        if domain == "esphome" and service == "irrigation_run_zones":
            litres = data.get("litres", [0] * 6)
            self._snapshot["state"] = "running"
            self._snapshot["pump_running"] = True
            self._snapshot["flow_m3h"] = DEFAULT_ZONE_FLOW_M3H * sum(1 for v in litres if v > 0)
            for idx, val in enumerate(litres[:6], start=1):
                if val > 0:
                    self._snapshot["zones"][str(idx)]["valve"] = True
                    self._snapshot["zones"][str(idx)]["owed_l"] = float(val)
                    self.db.log_water(idx, float(val), source="demo_run")
            self._snapshot["last_event"] = "Demo irrigation started"
        elif domain == "esphome" and service == "irrigation_run_subzones":
            litres_12 = data.get("litres", [0] * 12)
            self._snapshot["state"] = "running"
            self._snapshot["pump_running"] = True
            open_sub_count = sum(1 for v in litres_12 if v > 0)
            self._snapshot["flow_m3h"] = round((DEFAULT_ZONE_FLOW_M3H * 0.5) * open_sub_count, 1)
            for z in ALL_ZONES:
                la = float(litres_12[(z - 1) * 2]) if len(litres_12) > (z - 1) * 2 else 0.0
                lb = float(litres_12[(z - 1) * 2 + 1]) if len(litres_12) > (z - 1) * 2 + 1 else 0.0
                if la > 0 or lb > 0:
                    zd = self._snapshot["zones"][str(z)]
                    zd["valve_a"] = la > 0
                    zd["valve_b"] = lb > 0
                    zd["valve"] = True
                    zd["owed_a_l"] = la
                    zd["owed_b_l"] = lb
                    zd["owed_l"] = la + lb
                    self.db.log_water(z, la + lb, source="demo_run")
            self._snapshot["last_event"] = "Demo subzone irrigation started"
        elif domain == "script" and service == "irrigation_stop_all":
            self._snapshot["state"] = "idle"
            self._snapshot["pump_running"] = False
            self._snapshot["fert_valve"] = False
            self._snapshot["flow_m3h"] = 0.0
            for z in self._snapshot["zones"].values():
                z["valve"] = False
                z["valve_a"] = False
                z["valve_b"] = False
                z["owed_l"] = 0.0
                z["owed_a_l"] = 0.0
                z["owed_b_l"] = 0.0
            self._snapshot["last_event"] = "Stopped by command (demo)"
        elif domain == "script" and service == "irrigation_clear_fault":
            self._snapshot["fault"] = "none"
            self._snapshot["last_event"] = "Fault cleared (demo)"
        elif domain == "esphome" and service == "irrigation_dose":
            self._snapshot["fert_valve"] = True
            kg = float(data.get("kg", 0))
            if self._snapshot["tank_kg"] is not None:
                self._snapshot["tank_kg"] = round(max(0.0, self._snapshot["tank_kg"] - kg), 2)
            self._snapshot["last_event"] = f"Demo fertigation {kg} started"
        elif domain == "switch" and data.get("entity_id") == "switch.pump":
            self._snapshot["kill_switch_allowed"] = service == "turn_on"
        elif domain == "number" and service == "set_value":
            eid = data.get("entity_id", "")
            val = data.get("value")
            mapping = {
                "number.irrigation_zones_at_once": ("zones_at_once", int),
                "number.irrigation_overpressure_trip": ("overpressure_trip_bar", float),
                "number.irrigation_burst_low_pressure": ("burst_low_pressure_bar", float),
                "number.irrigation_no_flow_trip_after": ("no_flow_trip_s", int),
                "number.irrigation_resume_after_grid_stable": ("resume_delay_s", int),
                "number.irrigation_fallback_litres_per_zone": ("fallback_litres", float),
            }
            if eid in mapping:
                k, fn = mapping[eid]
                self._snapshot["safety"][k] = fn(val)
        elif domain == "input_boolean" and data.get("entity_id") == "input_boolean.irrigation_schedule":
            self._snapshot["schedule"]["enabled"] = service == "turn_on"
        elif domain == "input_datetime" and data.get("entity_id") == "input_datetime.irrigation_start_time":
            self._snapshot["schedule"]["start_time"] = data.get("time", "05:30:00")
        elif domain == "input_number" and service == "set_value":
            eid = data.get("entity_id", "")
            if eid == "input_number.irrigation_rain_skip_mm":
                self._snapshot["schedule"]["rain_skip_mm"] = float(data["value"])
            elif eid.startswith("input_number.irrigation_z") and eid.endswith("_peak_litres"):
                z = eid.split("_z", 1)[1].split("_", 1)[0]
                self._snapshot["schedule"]["peak_litres"][z] = float(data["value"])
        elif domain == "input_select" and data.get("entity_id") == "input_select.s2108_zone":
            try:
                self._snapshot["soil"]["s2108_zone"] = int(str(data.get("option", "1")).replace("Zone", "").strip())
            except ValueError:
                pass
        return {"ok": True, "mode": "demo"}
