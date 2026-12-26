"""Bridge between the Farm App and Home Assistant REST API (with safe demo/offline fallback)."""
from __future__ import annotations

import logging
import time
from typing import Any

import httpx

from .config import Settings
from .db import FarmDB

logger = logging.getLogger("farm_app.ha")


def _to_float(val: Any, default: float | None = None) -> float | None:
    try:
        if val in (None, "", "unknown", "unavailable", "nan", "NaN"):
            return default
        return float(val)
    except (TypeError, ValueError):
        return default


def _to_bool(val: Any) -> bool:
    return str(val).lower() in ("on", "true", "1", "yes")


class HABridge:
    def __init__(self, settings: Settings, db: FarmDB) -> None:
        self.settings = settings
        self.db = db
        self.connected: bool = False
        self.last_error: str = ""
        self.last_poll_ts: float = 0.0
        self._last_water_total_m3: float | None = None
        self._last_s2108_sig: str | None = None
        self._last_ms01_log_ts: float = 0.0

        # Live snapshot (real HA states or demo simulation when HA_URL is empty)
        self._snapshot: dict[str, Any] = self._make_demo_snapshot()

    def _make_demo_snapshot(self) -> dict[str, Any]:
        return {
            "mode": "demo" if self.settings.demo_mode else "ha",
            "ha_connected": False,
            "ha_url": self.settings.ha_url or "(demo mode — set HA_URL & HA_TOKEN to connect)",
            "state": "idle",
            "fault": "none",
            "last_event": "Demo mode ready",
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
                str(z): {"valve": False, "owed_l": 0.0, "expected_flow_m3h": 21.8}
                for z in range(1, 7)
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
                "season_factor": 0.55,
                "peak_litres": {str(z): 18000 for z in range(1, 7)},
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

    async def poll_once(self) -> dict[str, Any]:
        if not self.settings.ha_url or not self.settings.ha_token:
            self.connected = False
            self._snapshot["mode"] = "demo"
            self._snapshot["ha_connected"] = False
            return self._snapshot

        url = f"{self.settings.ha_url.rstrip('/')}/api/states"
        try:
            async with httpx.AsyncClient(timeout=8.0) as client:
                resp = await client.get(url, headers=self._headers())
                resp.raise_for_status()
                states_list = resp.json()
            by_id = {s["entity_id"]: s for s in states_list}
            self._ingest_ha_states(by_id)
            self.connected = True
            self.last_error = ""
            self.last_poll_ts = time.time()
        except Exception as exc:
            self.connected = False
            self.last_error = str(exc)
            self._snapshot["ha_connected"] = False
            self._snapshot["ha_error"] = self.last_error
            logger.warning("HA poll failed: %s", exc)
        return self._snapshot

    def _ingest_ha_states(self, by_id: dict[str, dict[str, Any]]) -> None:
        def st(eid: str, default: Any = None) -> Any:
            return by_id[eid]["state"] if eid in by_id else default

        p1 = _to_float(st("sensor.irrigation_pressure_before_filter"))
        p2 = _to_float(st("sensor.irrigation_pressure_after_filter"))
        dp = round(p1 - p2, 2) if (p1 is not None and p2 is not None) else None

        zones: dict[str, dict[str, Any]] = {}
        open_zones: list[int] = []
        for z in range(1, 7):
            is_open = _to_bool(st(f"binary_sensor.irrigation_zone_{z}_valve"))
            if is_open:
                open_zones.append(z)
            zones[str(z)] = {
                "valve": is_open,
                "owed_l": _to_float(st(f"sensor.irrigation_zone_{z}_water_owed"), 0.0),
                "expected_flow_m3h": _to_float(st(f"number.irrigation_zone_{z}_expected_flow"), 0.0),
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

        # Soil sensors (MS01 via configured entity + S2108 MQTT sensors)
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
                "season_factor": _to_float(st("sensor.irrigation_season_factor"), 1.0),
                "peak_litres": {
                    str(z): _to_float(st(f"input_number.irrigation_z{z}_peak_litres"), 0.0)
                    for z in range(1, 7)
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

    def snapshot_for_user(self, user: dict[str, Any]) -> dict[str, Any]:
        snap = dict(self._snapshot)
        allowed = set(user["allowed_zones"])
        snap["zones"] = {k: v for k, v in self._snapshot["zones"].items() if int(k) in allowed}
        if user["role"] == "viewer":
            snap.pop("safety", None)
            snap.pop("schedule", None)
        elif user["role"] == "caretaker":
            snap.pop("safety", None)
        return snap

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
            self._snapshot["flow_m3h"] = 21.8 * sum(1 for v in litres if v > 0)
            for idx, val in enumerate(litres[:6], start=1):
                if val > 0:
                    self._snapshot["zones"][str(idx)]["valve"] = True
                    self._snapshot["zones"][str(idx)]["owed_l"] = float(val)
                    self.db.log_water(idx, float(val), source="demo_run")
            self._snapshot["last_event"] = "Demo irrigation started"
        elif domain == "script" and service == "irrigation_stop_all":
            self._snapshot["state"] = "idle"
            self._snapshot["pump_running"] = False
            self._snapshot["fert_valve"] = False
            self._snapshot["flow_m3h"] = 0.0
            for z in self._snapshot["zones"].values():
                z["valve"] = False
                z["owed_l"] = 0.0
            self._snapshot["last_event"] = "Stopped by command (demo)"
        elif domain == "script" and service == "irrigation_clear_fault":
            self._snapshot["fault"] = "none"
            self._snapshot["last_event"] = "Fault cleared (demo)"
        elif domain == "esphome" and service == "irrigation_dose":
            self._snapshot["fert_valve"] = True
            kg = float(data.get("kg", 0))
            if self._snapshot["tank_kg"] is not None:
                self._snapshot["tank_kg"] = round(max(0.0, self._snapshot["tank_kg"] - kg), 2)
            self._snapshot["last_event"] = f"Demo fertigation {kg} kg started"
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
