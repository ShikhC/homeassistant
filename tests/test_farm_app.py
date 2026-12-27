"""Automated RBAC, zone isolation, View-As impersonation, weather sky, soil override, run progress, and ledger tests."""
from __future__ import annotations

import datetime as dt
import pathlib
import sys

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("httpx")
from fastapi.testclient import TestClient  # noqa: E402

APP_ROOT = pathlib.Path(__file__).resolve().parents[1] / "addons" / "farm_app"
if str(APP_ROOT) not in sys.path:
    sys.path.insert(0, str(APP_ROOT))

from app.config import Settings  # noqa: E402
from app.ha_bridge import classify_sky_scene  # noqa: E402
from app.main import create_app  # noqa: E402


@pytest.fixture()
def client(tmp_path: pathlib.Path):
    cfg = Settings(
        db_path=tmp_path / "farm.db",
        ha_url="",
        ha_token="",
        secret_key="test-secret-key-for-hmac-signing",
        default_admin_user="admin",
        default_admin_password="adminpassword",
        poll_interval_s=60,
        demo_mode=True,
    )
    app = create_app(cfg)
    with TestClient(app) as tc:
        yield tc


def _login(client: TestClient, username: str, password: str) -> dict[str, str]:
    r = client.post("/api/auth/login", json={"username": username, "password": password})
    assert r.status_code == 200, r.text
    token = r.json()["token"]
    return {"Authorization": f"Bearer {token}"}


def test_pwa_shell_assets_and_health_served(client: TestClient):
    h = client.get("/api/health")
    assert h.status_code == 200
    assert h.json()["ok"] is True
    for path in (
        "/",
        "/manifest.json",
        "/sw.js",
        "/static/styles.css",
        "/static/weather_fx.js",
        "/static/farm_map.js",
        "/static/charts.js",
        "/static/app.js",
        "/static/icon.svg",
    ):
        r = client.get(path)
        assert r.status_code == 200, f"Missing static asset: {path}"


def test_auth_required_and_invalid_login(client: TestClient):
    assert client.get("/api/status").status_code == 401
    bad = client.post("/api/auth/login", json={"username": "admin", "password": "wrong"})
    assert bad.status_code == 401


def test_rbac_matrix_and_viewer_zone_isolation(client: TestClient):
    admin_hdr = _login(client, "admin", "adminpassword")

    for uname, role, zones in (
        ("ctrl1", "controller", [1, 2, 3, 4, 5, 6]),
        ("care1", "caretaker", [1, 2, 3, 4, 5, 6]),
        ("tenant1", "viewer", [1, 2]),
    ):
        r = client.post(
            "/api/users",
            headers=admin_hdr,
            json={
                "username": uname,
                "display_name": uname.title(),
                "role": role,
                "password": "password123",
                "allowed_zones": zones,
            },
        )
        assert r.status_code == 201, r.text

    ctrl_hdr = _login(client, "ctrl1", "password123")
    care_hdr = _login(client, "care1", "password123")
    view_hdr = _login(client, "tenant1", "password123")

    # 1. Viewer cannot trigger ANY control, schedule, safety, zone config, or admin endpoints
    assert client.post("/api/control/run", headers=view_hdr, json={"zones": [1], "litres_per_zone": 500}).status_code == 403
    assert client.post("/api/control/stop", headers=view_hdr).status_code == 403
    assert client.post(
        "/api/control/fertigate",
        headers=view_hdr,
        json={"zones": [1], "fertiliser_type": "Urea", "target_kg": 1.0},
    ).status_code == 403
    assert client.post("/api/control/soil-spot-check", headers=view_hdr, json={"zone": 1}).status_code == 403
    assert client.post("/api/control/schedule", headers=view_hdr, json={"enabled": False}).status_code == 403
    assert client.post("/api/control/clear-fault", headers=view_hdr).status_code == 403
    assert client.post("/api/control/kill-switch", headers=view_hdr, json={"allowed": False}).status_code == 403
    assert client.patch("/api/zones/config/1", headers=view_hdr, json={"crop": "Hack"}).status_code == 403
    assert client.patch("/api/settings/app", headers=view_hdr, json={"weather_preview": "rain"}).status_code == 403
    assert client.get("/api/users", headers=view_hdr).status_code == 403
    assert client.get("/api/audit", headers=view_hdr).status_code == 403
    assert client.get("/api/auth/view-as-options", headers=view_hdr).status_code == 403

    # 2. Viewer status, zone_soil, zone_config & analytics strictly scoped to Zones 1 & 2
    st = client.get("/api/status", headers=view_hdr)
    assert st.status_code == 200
    farm = st.json()["farm"]
    assert sorted(farm["zones"].keys()) == ["1", "2"]
    assert sorted(farm["zone_soil"].keys()) == ["1", "2"]
    assert "safety" not in farm
    assert "schedule" not in farm

    zc = client.get("/api/zones/config", headers=view_hdr)
    assert zc.status_code == 200
    assert sorted(zc.json()["zones"].keys()) == ["1", "2"]

    assert client.get("/api/analytics/summary?days=30&zone=3", headers=view_hdr).status_code == 403
    assert client.get("/api/analytics/summary?days=30&zones=1,3", headers=view_hdr).status_code == 403
    a_ok = client.get("/api/analytics/summary?days=30&zone=1", headers=view_hdr)
    assert a_ok.status_code == 200
    assert list(a_ok.json()["water"]["per_zone_totals"].keys()) == ["1"]

    a_multi = client.get("/api/analytics/summary?days=30&zones=1,3,5", headers=admin_hdr)
    assert a_multi.status_code == 200
    assert sorted(a_multi.json()["water"]["per_zone_totals"].keys()) == ["1", "3", "5"]
    assert sorted(a_multi.json()["fertigation"]["by_zone"].keys()) == ["1", "3", "5"]

    # 3. Caretaker can run (litres or time), stop, fertigate, spot-check; CANNOT edit schedule/safety/admin
    assert client.post("/api/control/run", headers=care_hdr, json={"zones": [1, 2], "mode": "litres", "litres_per_zone": 600}).status_code == 200
    assert client.post("/api/control/run", headers=care_hdr, json={"zones": [3], "mode": "time", "minutes_per_zone": 15}).status_code == 200
    assert client.post("/api/control/stop", headers=care_hdr).status_code == 200
    assert client.post("/api/control/soil-spot-check", headers=care_hdr, json={"zone": 2, "moisture_pct": 34.5, "temp_c": 22.1, "ec_ds_m": 0.95}).status_code == 200
    assert client.post("/api/control/schedule", headers=care_hdr, json={"rain_skip_mm": 12}).status_code == 403
    assert client.post("/api/control/safety", headers=care_hdr, json={"zones_at_once": 1}).status_code == 403
    assert client.post("/api/control/clear-fault", headers=care_hdr).status_code == 403
    assert client.post("/api/control/kill-switch", headers=care_hdr, json={"allowed": False}).status_code == 403
    assert client.get("/api/audit", headers=care_hdr).status_code == 403

    # 4. Controller can edit schedule & view audit, CANNOT clear faults/kill switch/safety/users
    assert client.post("/api/control/schedule", headers=ctrl_hdr, json={"enabled": True, "rain_skip_mm": 15, "peak_litres": {"1": 19000}}).status_code == 200
    assert client.get("/api/audit", headers=ctrl_hdr).status_code == 200
    assert client.post("/api/control/clear-fault", headers=ctrl_hdr).status_code == 403
    assert client.post("/api/control/kill-switch", headers=ctrl_hdr, json={"allowed": False}).status_code == 403
    assert client.post("/api/control/safety", headers=ctrl_hdr, json={"overpressure_trip_bar": 3.5}).status_code == 403

    # 5. Admin can do everything
    assert client.post("/api/control/clear-fault", headers=admin_hdr).status_code == 200
    assert client.post("/api/control/kill-switch", headers=admin_hdr, json={"allowed": False}).status_code == 200
    assert client.post("/api/control/safety", headers=admin_hdr, json={"zones_at_once": 2, "overpressure_trip_bar": 3.4}).status_code == 200


def test_admin_view_as_impersonation_and_non_admin_blocking(client: TestClient):
    admin_hdr = _login(client, "admin", "adminpassword")
    tenant = client.post(
        "/api/users",
        headers=admin_hdr,
        json={
            "username": "ramesh",
            "display_name": "Ramesh Tenant",
            "role": "viewer",
            "password": "password123",
            "allowed_zones": [1, 2],
        },
    ).json()["user"]
    tenant_hdr = _login(client, "ramesh", "password123")

    # Admin views as specific Tenant user -> strictly sees Zones 1 & 2 and gets 403 on controls!
    as_tenant_hdr = {**admin_hdr, "X-View-As-User-Id": str(tenant["id"])}
    st = client.get("/api/status", headers=as_tenant_hdr)
    assert st.status_code == 200
    body = st.json()
    assert body["user"]["impersonating"] is True
    assert body["user"]["role"] == "viewer"
    assert body["user"]["real_role"] == "admin"
    assert sorted(body["farm"]["zones"].keys()) == ["1", "2"]
    assert sorted(body["farm"]["zone_soil"].keys()) == ["1", "2"]
    assert client.post("/api/control/stop", headers=as_tenant_hdr).status_code == 403
    # Real Admin can still fetch view-as options while previewing
    assert client.get("/api/auth/view-as-options", headers=as_tenant_hdr).status_code == 200

    # Non-admin trying to spoof X-View-As-Role: admin is strictly ignored!
    spoof_hdr = {**tenant_hdr, "X-View-As-Role": "admin"}
    sp_st = client.get("/api/status", headers=spoof_hdr)
    assert sp_st.status_code == 200
    assert sp_st.json()["user"]["role"] == "viewer"
    assert sp_st.json()["user"]["impersonating"] is False
    assert client.get("/api/users", headers=spoof_hdr).status_code == 403


def test_soil_override_priority_and_stale_fallback(client: TestClient):
    admin_hdr = _login(client, "admin", "adminpassword")

    # Zone 5 in demo seed is 72h old (> 48h default override), so it falls back to farm_avg!
    st = client.get("/api/status", headers=admin_hdr).json()["farm"]
    assert st["zone_soil"]["5"]["is_override"] is False
    assert st["zone_soil"]["5"]["source"] == "farm_avg"
    assert st["zone_soil"]["1"]["is_override"] is True

    # Logging a fresh S2108 reading for Zone 5 immediately overrides farm average
    r = client.post("/api/control/soil-spot-check", headers=admin_hdr, json={"zone": 5, "moisture_pct": 18.2, "temp_c": 24.0})
    assert r.status_code == 200
    st2 = client.get("/api/status", headers=admin_hdr).json()["farm"]
    assert st2["zone_soil"]["5"]["is_override"] is True
    assert st2["zone_soil"]["5"]["moisture_pct"] == pytest.approx(18.2, abs=0.1)

    # Admin configures a dedicated HA soil sensor for Zone 3 and verifies override priority
    zc = client.patch("/api/zones/config/3", headers=admin_hdr, json={"crop": "Capsicum", "soil_sensor_entity": "sensor.z3_moisture"})
    assert zc.status_code == 200
    client.app.state.ha._latest_ha_by_id["sensor.z3_moisture"] = {"entity_id": "sensor.z3_moisture", "state": "47.3"}
    st3 = client.get("/api/status", headers=admin_hdr).json()["farm"]
    assert st3["zone_soil"]["3"]["source"] == "zone_sensor"
    assert st3["zone_soil"]["3"]["moisture_pct"] == pytest.approx(47.3, abs=0.1)
    assert st3["zone_soil"]["3"]["crop"] == "Capsicum"


def test_multi_zone_fertigation_progress_and_preview_run(client: TestClient):
    admin_hdr = _login(client, "admin", "adminpassword")

    # Add liquid fertiliser with default_unit = L
    added = client.post("/api/fertilisers", headers=admin_hdr, json={"name": "Humic Liquid", "description": "Biostimulant", "default_unit": "L"})
    assert added.status_code == 201
    assert added.json()["fertiliser"]["default_unit"] == "L"
    fert_id = added.json()["fertiliser"]["id"]

    # Trigger multi-zone fertigation (5 L per zone across Zones 1, 2, 4)
    f_res = client.post(
        "/api/control/fertigate",
        headers=admin_hdr,
        json={
            "zones": [1, 2, 4],
            "fertiliser_type": "Humic Liquid",
            "target_kg": 5.0,
            "unit": "L",
            "per_zone": True,
            "water_mode": "time",
            "water_minutes": 10,
            "max_minutes": 15,
            "source": "app",
            "notes": "Liquid feed test",
        },
    )
    assert f_res.status_code == 200, f_res.text
    st = client.get("/api/status", headers=admin_hdr).json()["farm"]
    ar = st["active_run"]
    assert ar is not None
    assert ar["has_fertigation"] is True
    assert ar["fertiliser_type"] == "Humic Liquid"
    assert ar["fert_unit"] == "L"
    assert ar["mode"] == "time"
    assert [z["zone"] for z in ar["zones"]] == [1, 2, 4]
    assert all(z["fert_target"] == pytest.approx(5.0, abs=0.01) for z in ar["zones"])

    # Stop run -> active_run clears; test safe Admin preview simulation
    assert client.post("/api/control/stop", headers=admin_hdr).status_code == 200
    assert client.post("/api/preview/run", headers=admin_hdr, json={"enabled": True}).status_code == 200
    st_prev = client.get("/api/status", headers=admin_hdr).json()["farm"]
    assert st_prev["active_run"]["is_preview"] is True
    assert [z["status"] for z in st_prev["active_run"]["zones"]] == ["done", "done", "in_progress", "queued"]

    # Archive fertiliser
    assert client.patch(f"/api/fertilisers/{fert_id}", headers=admin_hdr, json={"active": False}).status_code == 200
    active_names = [f["name"] for f in client.get("/api/fertilisers", headers=admin_hdr).json()["fertilisers"]]
    assert "Humic Liquid" not in active_names


def test_weather_forecast_sky_scene_classification():
    assert classify_sky_scene("sunny", [{"condition": "rainy", "precipitation": 1.2}], 26.0, 12) == "rain"
    assert classify_sky_scene("cloudy", [{"condition": "lightning-rainy", "precipitation": 5.0}], 24.0, 15) == "storm"
    assert classify_sky_scene("cloudy", [{"condition": "fog", "precipitation": 0.0}], 11.0, 7) == "fog"
    assert classify_sky_scene("sunny", [{"condition": "sunny", "precipitation": 0.0}], 41.0, 14) == "heat"
    assert classify_sky_scene("clear-night", [{"condition": "clear-night", "precipitation": 0.0}], 18.0, 22) == "clear_night"
    assert classify_sky_scene("sunny", [{"condition": "sunny", "precipitation": 0.0}], 27.0, 11) == "sunny"


def test_per_zone_run_plan_mixed_water_modes_and_single_nutrient(client: TestClient):
    admin_hdr = _login(client, "admin", "adminpassword")

    # Viewer cannot submit a run-plan
    client.post(
        "/api/users",
        headers=admin_hdr,
        json={"username": "v2", "display_name": "V2", "role": "viewer", "password": "password123", "allowed_zones": [1, 2]},
    )
    v_hdr = _login(client, "v2", "password123")
    assert client.post(
        "/api/control/run-plan",
        headers=v_hdr,
        json={"items": [{"zone": 1, "water_mode": "litres", "water_litres": 1000}]},
    ).status_code == 403

    # Duplicate zone rejected
    assert client.post(
        "/api/control/run-plan",
        headers=admin_hdr,
        json={
            "items": [
                {"zone": 1, "water_mode": "litres", "water_litres": 1000},
                {"zone": 1, "water_mode": "litres", "water_litres": 2000},
            ]
        },
    ).status_code == 400

    # Mixed run: Z1 (2500L + 5kg NPK), Z4 (12 min + 3kg NPK), Z6 (1800L water-only, 0kg)
    r = client.post(
        "/api/control/run-plan",
        headers=admin_hdr,
        json={
            "fertiliser_type": "NPK 19-19-19",
            "fert_unit": "kg",
            "max_minutes": 25,
            "notes": "Per-zone custom run",
            "items": [
                {"zone": 1, "water_mode": "litres", "water_litres": 2500, "fert_target": 5.0},
                {"zone": 4, "water_mode": "time", "water_minutes": 12, "fert_target": 3.0},
                {"zone": 6, "water_mode": "litres", "water_litres": 1800, "fert_target": 0.0},
            ],
        },
    )
    assert r.status_code == 200, r.text
    st = client.get("/api/status", headers=admin_hdr).json()["farm"]
    ar = st["active_run"]
    assert ar["has_fertigation"] is True
    assert ar["fertiliser_type"] == "NPK 19-19-19"
    assert ar["total_fert_target"] == pytest.approx(8.0, abs=0.01)
    by_z = {z["zone"]: z for z in ar["zones"]}
    assert by_z[1]["water_mode"] == "litres" and by_z[1]["water_target_l"] == 2500.0 and by_z[1]["fert_target"] == 5.0
    assert by_z[4]["water_mode"] == "time" and by_z[4]["time_target_min"] == 12.0 and by_z[4]["fert_target"] == 3.0
    assert by_z[6]["water_mode"] == "litres" and by_z[6]["water_target_l"] == 1800.0 and by_z[6]["fert_target"] == 0.0
    # Fertigation ledger only includes zones that actually received fertiliser (1 & 4, not 6!)
    assert r.json()["record"]["zones"] == [1, 4]

    # Subzone split test: Z2a alone + Z4a & Z4b separately; reject overlapping Z4 both + Z4a
    assert client.post(
        "/api/control/run-plan",
        headers=admin_hdr,
        json={
            "items": [
                {"zone": 4, "subzone": "both", "water_mode": "litres", "water_litres": 2000},
                {"zone": 4, "subzone": "a", "water_mode": "litres", "water_litres": 1000},
            ]
        },
    ).status_code == 400

    r_sub = client.post(
        "/api/control/run-plan",
        headers=admin_hdr,
        json={
            "fertiliser_type": "SOP 0-0-50",
            "fert_unit": "kg",
            "items": [
                {"zone": 2, "subzone": "a", "water_mode": "litres", "water_litres": 1000, "fert_target": 2.0},
                {"zone": 4, "subzone": "a", "water_mode": "time", "water_minutes": 10, "fert_target": 1.5},
                {"zone": 4, "subzone": "b", "water_mode": "litres", "water_litres": 900, "fert_target": 0.0},
            ],
        },
    )
    assert r_sub.status_code == 200, r_sub.text
    st_sub = client.get("/api/status", headers=admin_hdr).json()["farm"]
    sub_items = {(z["zone"], z["subzone"]): z for z in st_sub["active_run"]["zones"]}
    assert (2, "a") in sub_items and (4, "a") in sub_items and (4, "b") in sub_items
    assert sub_items[(2, "a")]["fert_target"] == 2.0
    assert sub_items[(4, "b")]["fert_target"] == 0.0
    # Half-zone expected flow (10.9 m3/h) for 10 min -> ~1816.7 L (not whole-zone 3633 L!)
    assert sub_items[(4, "a")]["water_target_l"] == pytest.approx(1816.7, abs=5.0)


def test_crop_fertigation_schedules_csv_subzone_scaling_and_suggestions(client: TestClient):
    admin_hdr = _login(client, "admin", "adminpassword")

    # 1. Default Moradabad Open-Field Watermelon schedule is seeded & downloadable as CSV
    scheds = client.get("/api/crops/schedules", headers=admin_hdr).json()["schedules"]
    assert len(scheds) >= 1
    wm = scheds[0]
    assert "Watermelon" in wm["name"]
    csv_resp = client.get(f"/api/crops/schedules/{wm['id']}/csv", headers=admin_hdr)
    assert csv_resp.status_code == 200
    assert "Calcium Nitrate" in csv_resp.text and "SOP 0-0-50" in csv_resp.text

    # 2. Upload custom CSV schedule (Admin/Controller allowed; Caretaker/Viewer 403)
    client.post(
        "/api/users",
        headers=admin_hdr,
        json={"username": "care_crop", "display_name": "Care", "role": "caretaker", "password": "password123"},
    )
    client.post(
        "/api/users",
        headers=admin_hdr,
        json={"username": "ten_crop", "display_name": "Tenant Z1", "role": "viewer", "password": "password123", "allowed_zones": [1]},
    )
    care_hdr = _login(client, "care_crop", "password123")
    ten_hdr = _login(client, "ten_crop", "password123")

    sample_csv = (
        "stage_name,day_from,day_to,every_n_days,fertiliser_type,dose_per_zone,unit,water_litres,notes\n"
        "Starter,1,20,4,MAP 12-61-0,2.0,kg,1800,Rooting\n"
        "Fruiting,21,60,3,SOP 0-0-50,4.0,kg,3000,Quality\n"
    )
    assert client.post(
        "/api/crops/schedules/import-csv",
        headers=care_hdr,
        json={"name": "Tomato Test", "csv_text": sample_csv},
    ).status_code == 403
    imp = client.post(
        "/api/crops/schedules/import-csv",
        headers=admin_hdr,
        json={"name": "Tomato Test", "description": "Uploaded CSV", "csv_text": sample_csv},
    )
    assert imp.status_code == 201, imp.text
    assert len(imp.json()["schedule"]["steps"]) == 2

    # 3. Tag Z1 (whole, 0.4 ha) and Z2a (subzone a, 0.2 ha) with Watermelon at Day 39 (Flowering & Fruit Set)
    ref_date = dt.date(2027, 3, 25)
    sow_date = (ref_date - dt.timedelta(days=38)).isoformat()  # DAS = 39 -> Flowering & Fruit Set (Day 36-50)
    assert client.post(
        "/api/crops/plantings",
        headers=admin_hdr,
        json={"zone": 1, "subzone": "both", "schedule_id": wm["id"], "sow_date": sow_date, "variety": "Sugar Baby"},
    ).status_code == 201
    assert client.post(
        "/api/crops/plantings",
        headers=admin_hdr,
        json={"zone": 2, "subzone": "a", "schedule_id": wm["id"], "sow_date": sow_date, "variety": "Madhubala"},
    ).status_code == 201

    sug = client.get(f"/api/crops/suggestions?date={ref_date.isoformat()}", headers=admin_hdr).json()
    assert len(sug["plantings"]) == 2
    assert sug["plantings"][0]["das"] == 39
    assert sug["plantings"][0]["current_stage"] == "Flowering & Fruit Set"

    # Single-nutrient grouping for Calcium Nitrate: Z1 = 3.5 kg (full) + Z2a = 1.75 kg (0.5x subzone!) = 5.25 kg
    ca_group = next(g for g in sug["recommended_runs"] if g["fertiliser_type"] == "Calcium Nitrate")
    assert ca_group["total_dose"] == pytest.approx(5.25, abs=0.01)
    by_tag = {z["zone_tag"]: z for z in ca_group["zones"]}
    assert by_tag["Z1"]["dose"] == pytest.approx(3.5, abs=0.01)
    assert by_tag["Z1"]["water_litres"] == pytest.approx(3000.0, abs=1.0)
    assert by_tag["Z2a"]["dose"] == pytest.approx(1.75, abs=0.01)
    assert by_tag["Z2a"]["water_litres"] == pytest.approx(1500.0, abs=1.0)

    # 4. Tenant restricted to Zone 1 only sees Z1 planting & suggestions (zero leakage of Z2a)
    ten_sug = client.get(f"/api/crops/suggestions?date={ref_date.isoformat()}", headers=ten_hdr).json()
    assert [p["zone"] for p in ten_sug["plantings"]] == [1]
    assert all(it["zone"] == 1 for it in ten_sug["items"])

    # 5. Once Calcium Nitrate is logged for Zone 1 today, Z1 advances +4 days (upcoming) while Z2a remains due!
    client.app.state.db.log_fertigation(
        zones=[1],
        fertiliser_type="Calcium Nitrate",
        target_kg=3.5,
        actual_kg=3.5,
        water_litres=3000.0,
        triggered_by="admin",
        source="app",
        status="completed",
        ts=f"{ref_date.isoformat()}T08:00:00+00:00",
    )
    sug2 = client.get(f"/api/crops/suggestions?date={ref_date.isoformat()}", headers=admin_hdr).json()
    z1_ca = next(it for it in sug2["items"] if it["zone_tag"] == "Z1" and it["fertiliser_type"] == "Calcium Nitrate")
    z2a_ca = next(it for it in sug2["items"] if it["zone_tag"] == "Z2a" and it["fertiliser_type"] == "Calcium Nitrate")
    assert z1_ca["status"] == "upcoming" and z1_ca["due_in_days"] == 4
    assert z2a_ca["status"] in ("due_today", "overdue")

    # 6. Subzone-isolated fertigation tracking: tag Z4a (Watermelon) and Z4b (Watermelon) separately;
    #    feeding Z4a ONLY must NOT mark Z4b as fed!
    assert client.post(
        "/api/crops/plantings",
        headers=admin_hdr,
        json={"zone": 4, "subzone": "a", "schedule_id": wm["id"], "sow_date": sow_date},
    ).status_code == 201
    assert client.post(
        "/api/crops/plantings",
        headers=admin_hdr,
        json={"zone": 4, "subzone": "b", "schedule_id": wm["id"], "sow_date": sow_date},
    ).status_code == 201
    client.app.state.db.log_fertigation(
        zones=[4],
        subzones=["4a"],
        fertiliser_type="Calcium Nitrate",
        target_kg=1.75,
        actual_kg=1.75,
        water_litres=1500.0,
        triggered_by="admin",
        source="app",
        status="completed",
        ts=f"{ref_date.isoformat()}T09:00:00+00:00",
    )
    sug3 = client.get(f"/api/crops/suggestions?date={ref_date.isoformat()}", headers=admin_hdr).json()
    z4a_ca = next(it for it in sug3["items"] if it["zone_tag"] == "Z4a" and it["fertiliser_type"] == "Calcium Nitrate")
    z4b_ca = next(it for it in sug3["items"] if it["zone_tag"] == "Z4b" and it["fertiliser_type"] == "Calcium Nitrate")
    assert z4a_ca["status"] == "upcoming" and z4a_ca["due_in_days"] == 4
    assert z4b_ca["status"] in ("due_today", "overdue")

    # 7. Batch 1.5-acre crop block tagging: Z1a + Z1b + Z2a = Watermelon, Z2b = Tomato Test
    tomato_id = imp.json()["schedule"]["id"]
    b_wm = client.post(
        "/api/crops/plantings/batch",
        headers=admin_hdr,
        json={"slots": ["1a", "1b", "2a"], "schedule_id": wm["id"], "sow_date": sow_date, "variety": "Sugar Baby"},
    )
    assert b_wm.status_code == 201, b_wm.text
    assert [(p["zone"], p["subzone"]) for p in b_wm.json()["plantings"]] == [(1, "both"), (2, "a")]

    b_tom = client.post(
        "/api/crops/plantings/batch",
        headers=admin_hdr,
        json={"slots": ["2b"], "schedule_id": tomato_id, "sow_date": sow_date},
    )
    assert b_tom.status_code == 201, b_tom.text
    zc2 = client.get("/api/zones/config", headers=admin_hdr).json()["zones"]["2"]
    assert "Watermelon" in zc2["crop_a"]
    assert "Tomato" in zc2["crop_b"]

    # Manual per-subzone label edit on Zone 3
    z3_upd = client.patch("/api/zones/config/3", headers=admin_hdr, json={"crop_a": "Capsicum", "crop_b": "Okra"})
    assert z3_upd.status_code == 200
    assert z3_upd.json()["zone"]["crop_a"] == "Capsicum"
    assert z3_upd.json()["zone"]["crop_b"] == "Okra"
    assert "Capsicum" in z3_upd.json()["zone"]["crop"] and "Okra" in z3_upd.json()["zone"]["crop"]

    # 8. Delete saved crop schedule: Controller gets 403, Admin gets 200 and schedule is removed
    client.post(
        "/api/users",
        headers=admin_hdr,
        json={"username": "ctrl_crop", "display_name": "Ctrl", "role": "controller", "password": "password123"},
    )
    ctrl_hdr = _login(client, "ctrl_crop", "password123")
    assert client.delete(f"/api/crops/schedules/{tomato_id}", headers=ctrl_hdr).status_code == 403
    assert client.delete(f"/api/crops/schedules/{tomato_id}", headers=admin_hdr).status_code == 200
    remaining_ids = [s["id"] for s in client.get("/api/crops/schedules", headers=admin_hdr).json()["schedules"]]
    assert tomato_id not in remaining_ids


def test_user_disable_and_password_change(client: TestClient):
    admin_hdr = _login(client, "admin", "adminpassword")
    created = client.post(
        "/api/users",
        headers=admin_hdr,
        json={"username": "worker1", "display_name": "Worker 1", "role": "caretaker", "password": "password123"},
    ).json()["user"]

    w_hdr = _login(client, "worker1", "password123")
    assert client.post("/api/auth/password", headers=w_hdr, json={"current_password": "password123", "new_password": "newpassword456"}).status_code == 200
    assert client.post("/api/auth/login", json={"username": "worker1", "password": "password123"}).status_code == 401
    _login(client, "worker1", "newpassword456")

    assert client.patch(f"/api/users/{created['id']}", headers=admin_hdr, json={"active": False}).status_code == 200
    assert client.post("/api/auth/login", json={"username": "worker1", "password": "newpassword456"}).status_code == 401
