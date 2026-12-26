"""Automated RBAC, zone isolation, ledger, and API tests for the Farm Role-Based App."""
from __future__ import annotations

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


def test_pwa_shell_assets_served(client: TestClient):
    h = client.get("/api/health")
    assert h.status_code == 200
    assert h.json()["ok"] is True
    for path in ("/", "/manifest.json", "/sw.js", "/static/styles.css", "/static/charts.js", "/static/app.js", "/static/icon.svg"):
        r = client.get(path)
        assert r.status_code == 200, f"Missing static asset: {path}"


def test_auth_required_and_invalid_login(client: TestClient):
    assert client.get("/api/status").status_code == 401
    bad = client.post("/api/auth/login", json={"username": "admin", "password": "wrong"})
    assert bad.status_code == 401


def test_rbac_matrix_and_viewer_zone_isolation(client: TestClient):
    admin_hdr = _login(client, "admin", "adminpassword")

    # Admin creates Controller, Caretaker, and Viewer (restricted to Zones 1 & 2)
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

    # 1. Viewer cannot trigger ANY control, schedule, safety, or admin endpoints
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
    assert client.get("/api/users", headers=view_hdr).status_code == 403
    assert client.get("/api/audit", headers=view_hdr).status_code == 403

    # 2. Viewer status & analytics strictly scoped to Zones 1 & 2
    st = client.get("/api/status", headers=view_hdr)
    assert st.status_code == 200
    farm = st.json()["farm"]
    assert sorted(farm["zones"].keys()) == ["1", "2"]
    assert "safety" not in farm
    assert "schedule" not in farm

    # Viewer requesting Zone 3 analytics gets 403; requesting Zone 1 succeeds
    assert client.get("/api/analytics/summary?days=30&zone=3", headers=view_hdr).status_code == 403
    a_ok = client.get("/api/analytics/summary?days=30&zone=1", headers=view_hdr)
    assert a_ok.status_code == 200
    assert list(a_ok.json()["water"]["per_zone_totals"].keys()) == ["1"]

    a_all = client.get("/api/analytics/summary?days=30", headers=view_hdr)
    assert a_all.status_code == 200
    assert sorted(a_all.json()["water"]["per_zone_totals"].keys()) == ["1", "2"]

    # 3. Caretaker can run/stop/fertigate/spot-check, CANNOT edit schedule/safety/clear-fault/kill-switch/users/audit
    assert client.post("/api/control/run", headers=care_hdr, json={"zones": [1, 2], "litres_per_zone": 600}).status_code == 200
    assert client.post("/api/control/stop", headers=care_hdr).status_code == 200
    assert client.post("/api/control/soil-spot-check", headers=care_hdr, json={"zone": 2, "moisture_pct": 34.5, "temp_c": 22.1, "ec_ds_m": 0.95}).status_code == 200
    assert client.post("/api/control/schedule", headers=care_hdr, json={"rain_skip_mm": 12}).status_code == 403
    assert client.post("/api/control/safety", headers=care_hdr, json={"zones_at_once": 1}).status_code == 403
    assert client.post("/api/control/clear-fault", headers=care_hdr).status_code == 403
    assert client.post("/api/control/kill-switch", headers=care_hdr, json={"allowed": False}).status_code == 403
    assert client.get("/api/audit", headers=care_hdr).status_code == 403
    assert client.post("/api/fertilisers", headers=care_hdr, json={"name": "Boron"}).status_code == 403

    # 4. Controller can edit schedule & view audit, CANNOT clear faults, flip kill switch, edit safety, or manage users/fertilisers
    assert client.post("/api/control/schedule", headers=ctrl_hdr, json={"enabled": True, "rain_skip_mm": 15, "peak_litres": {"1": 19000}}).status_code == 200
    assert client.get("/api/audit", headers=ctrl_hdr).status_code == 200
    assert client.post("/api/control/clear-fault", headers=ctrl_hdr).status_code == 403
    assert client.post("/api/control/kill-switch", headers=ctrl_hdr, json={"allowed": False}).status_code == 403
    assert client.post("/api/control/safety", headers=ctrl_hdr, json={"overpressure_trip_bar": 3.5}).status_code == 403
    assert client.post("/api/users", headers=ctrl_hdr, json={"username": "x", "display_name": "X", "role": "viewer", "password": "password123"}).status_code == 403

    # 5. Admin can do everything
    assert client.post("/api/control/clear-fault", headers=admin_hdr).status_code == 200
    assert client.post("/api/control/kill-switch", headers=admin_hdr, json={"allowed": False}).status_code == 200
    assert client.post("/api/control/safety", headers=admin_hdr, json={"zones_at_once": 2, "overpressure_trip_bar": 3.4}).status_code == 200


def test_fertiliser_catalog_and_fertigation_ledger(client: TestClient):
    admin_hdr = _login(client, "admin", "adminpassword")

    # Add custom fertiliser type
    added = client.post("/api/fertilisers", headers=admin_hdr, json={"name": "Humic Acid", "description": "Root biostimulant"})
    assert added.status_code == 201
    fert_id = added.json()["fertiliser"]["id"]

    # Log a fertigation event with the new fertiliser
    f_res = client.post(
        "/api/control/fertigate",
        headers=admin_hdr,
        json={
            "zones": [3, 4],
            "fertiliser_type": "Humic Acid",
            "target_kg": 2.4,
            "water_litres": 1200,
            "max_minutes": 15,
            "source": "app",
            "notes": "Test batch",
        },
    )
    assert f_res.status_code == 200, f_res.text

    # Verify it appears in analytics under Humic Acid for Zone 3
    ana = client.get("/api/analytics/summary?days=7&zone=3", headers=admin_hdr)
    assert ana.status_code == 200
    fert_stats = ana.json()["fertigation"]
    assert fert_stats["by_type"]["Humic Acid"] == pytest.approx(1.2, abs=0.01)

    # Archive the fertiliser and ensure it hides from active list
    patch = client.patch(f"/api/fertilisers/{fert_id}", headers=admin_hdr, json={"active": False})
    assert patch.status_code == 200
    active_names = [f["name"] for f in client.get("/api/fertilisers", headers=admin_hdr).json()["fertilisers"]]
    assert "Humic Acid" not in active_names


def test_user_disable_and_password_change(client: TestClient):
    admin_hdr = _login(client, "admin", "adminpassword")
    created = client.post(
        "/api/users",
        headers=admin_hdr,
        json={"username": "worker1", "display_name": "Worker 1", "role": "caretaker", "password": "password123"},
    ).json()["user"]

    # Worker changes own password
    w_hdr = _login(client, "worker1", "password123")
    r_pw = client.post("/api/auth/password", headers=w_hdr, json={"current_password": "password123", "new_password": "newpassword456"})
    assert r_pw.status_code == 200
    assert client.post("/api/auth/login", json={"username": "worker1", "password": "password123"}).status_code == 401
    _login(client, "worker1", "newpassword456")

    # Admin disables worker; login immediately rejected
    assert client.patch(f"/api/users/{created['id']}", headers=admin_hdr, json={"active": False}).status_code == 200
    assert client.post("/api/auth/login", json={"username": "worker1", "password": "newpassword456"}).status_code == 401
