# Farm Irrigation & Fertigation App (Role-Based PWA + Home Assistant Add-on)

An installable, offline-ready mobile web app (PWA) for everyone on the farm. It talks to your Home Assistant APIs using a single backend service while enforcing **4 strict server-side user roles**:

| Role | Live Status & Charts | Irrigate / Stop / Fertigate / S2108 Tag | Edit Daily Schedule & Peak Litres | Clear Faults / 7.5 hp Kill Switch / Safety Limits | Manage Users & Fertiliser Catalog |
| --- | --- | --- | --- | --- | --- |
| **Admin** | All 6 zones | Yes | Yes | Yes | Yes |
| **Controller** | All 6 zones | Yes | Yes | No | No (view Audit Log) |
| **Caretaker** | All 6 zones | Yes | No | No | No |
| **Viewer (Tenant)** | Assigned zones only | No (read-only) | No | No | No |

## Features
- **Zero external CDNs:** works 100% offline on rural farm Wi-Fi.
- **Installable Phone App:** open `http://<host>:8099` on Android Chrome or iPhone Safari and tap **Add to Home Screen**.
- **Fertigation Ledger & Editable Catalog:** choose zones, fertiliser type (Admin can add/archive types anytime), target kg, carrier water, and notes; every run is recorded in SQLite (`/data/farm.db`) with user and source (`app` or `tough`).
- **Overall Farm & Per-Zone Charts:** Water delivered (L/day), Fertigation by fertiliser type (kg), Soil Moisture (%), Soil Temperature (°C), and Soil EC / Pore EC (dS/m).
- **Safe alongside your existing Moradabad Home Assistant:** runs as a separate Local Add-on and does not touch your existing home dashboards, automations, or Zigbee2MQTT.

---

## Mode 1: Home Assistant OS Local App (Moradabad HP ProDesk / HAOS VM)

1. Copy `addons/farm_app` to `/local_apps/farm_app` on HAOS 2026.2+ (or `/addons/local/farm_app` on older HAOS).
2. In Home Assistant: **Settings → Apps → Install app → ⋮ → Check for updates** (or run `ha store reload` in Terminal & SSH).
3. Under **Local apps**, open **Farm Irrigation & Fertigation App** → **Install**.
4. In the **Configuration** tab, set your `admin_user` and `admin_password`, then click **Start**.
5. No HA token is needed — the app automatically authenticates with Home Assistant using `SUPERVISOR_TOKEN`.
6. Open `http://<ha-ip>:8099` on any phone on farm Wi-Fi.

---

## Mode 2: UGREEN NAS Docker (Alongside a Fresh Home Assistant Instance)

1. In your NAS Home Assistant, click your profile (bottom-left) → **Security** → **Long-Lived Access Tokens** → **Create Token** (name it `Farm App`).
2. Copy `addons/farm_app` to your NAS and run:

```bash
HA_URL="http://<nas-ha-ip>:8123" HA_TOKEN="<your-long-lived-token>" ADMIN_PASSWORD="<strong-password>" docker compose up -d --build
```

3. Open `http://<nas-ip>:8099`.

---

## Mode 3: Local Windows Preview (Demo Mode or Live HA)

```powershell
cd D:\Antigravity\homeassistant\addons\farm_app
D:\farm-app-venv\Scripts\uvicorn.exe app.main:app --host 0.0.0.0 --port 8099
```

- When `HA_URL` and `HA_TOKEN` are unset, the app runs in **Demo Mode** with 10 days of realistic water, fertigation, and soil data so you can test every role, chart, and control immediately.
- Default demo login: `admin` / `farmadmin123` (change in Account → Change Password or via `ADMIN_PASSWORD`).
