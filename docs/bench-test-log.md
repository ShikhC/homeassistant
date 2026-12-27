# Netherlands Bench-Test Checklist & Live Log

Step-by-step instructions, verification checks, and live pass/fail log for building, flashing, and bench-testing all hardware in the Netherlands before the February 2027 India trip.

**Reference docs:** `docs/windows-bench-guide.md`, `docs/india-trip-plan.md`, `esphome/README.md`, `docs/superpowers/specs/2026-12-12-drip-irrigation-design.md`.

**Safety rule (all bench steps):** Use **only 24 V DC bench power** (or 5 V USB / 3.3 V FT232 as stated). **Never** connect 230 V mains on the bench; keep the 24 V AC transformer in its box.

---

## Bench Environment Record

| Item | Value |
|---|---|
| Host OS | Windows (PowerShell) |
| Repo path | `D:\Antigravity\homeassistant` |
| Python | 3.14.0 |
| ESPHome venv | `D:\esphome-venv` (`esphome==2026.11.3`) |
| Toolchain / build caches | `D:\esphome-cache` (`idf`, `esphome`, `arduino8266`, `pio-ccache`) and `D:\pio` *(moved off `C:` due to low free space)* |
| Controller board | Waveshare ESP32-S3-ETH-8DI-8RO (`COM3` over USB-C) |
| Controller MAC / LAN IP | `28:84:85:3B:E0:67` / `192.168.68.83` *(use `http://192.168.68.83:80` on Windows browsers so HTTPS auto-upgrade doesn't cause `ERR_CONNECTION_REFUSED`)* |
| Secrets file | `esphome/secrets.yaml` (git-ignored — back up to password manager!) |

---

## Phase 1: Windows Laptop & ESPHome Setup

| Step | Instruction | What we check | Status | Notes |
|---|---|---|---|---|
| 1.1 | Verify Python, Git, Windows Long Paths (`LongPathsEnabled=1`), PowerShell `RemoteSigned` | All present and enabled | ✅ Done | Python 3.14.0, Git 2.24.1, LongPaths=1 |
| 1.2 | Verify `esphome/secrets.yaml` has all 9 required keys | All keys populated (no `REPLACE_ME`) | ✅ Done | All 9 keys present (`irrigation_web_username` is `admin`) |
| 1.3 | Create `D:\esphome-venv`, redirect ESPHome/IDF/PlatformIO caches to `D:\`, install `esphome==2026.11.3` | `esphome config irrigation-bench.yaml` prints `Configuration is valid!` | ✅ Done | Passed |
| 1.4 | First compile of `esphome/irrigation-bench.yaml` (downloads ESP-IDF 5.5.6 toolchain) | Ends with `Successfully compiled program.` | ✅ Done | RAM 21.0%, Flash 7.5% |

---

## Phase 2: Pump-Room Controller (`Waveshare ESP32-S3-ETH-8DI-8RO`) — Bench Build

### 2A. USB-C Flash (`irrigation-bench.yaml`)
- **Instruction:** Plug **only** the USB-C data cable from the Waveshare board into the Windows PC (24 V unplugged, terminals empty). Detect COM port and run `esphome upload irrigation-bench.yaml --device COM3`.
- **What we check:** Upload hash verified; boot log shows `PCA9554` at `0x20` (`Warning: 0, Error: 0`), `PCF85063` RTC at `0x51`, and `W5500` Ethernet initialized.
- **Status:** ✅ Done (2026-12-23) — flashed cleanly on `COM3`; all onboard chips detected with 0 errors.

### 2B. 24 V Bench Power & Ethernet
- **Instruction:** Unplug USB-C. Wire 24 V 2 A bench adapter's `+ / −` barrel screw attachment to the Waveshare `7–36V` (`+` / `−`) screw terminals using two short wires (verify `+24 V` polarity with multimeter first). Connect Cat6 cable to home router LAN port and plug in the 24 V adapter.
- **What we check:** Board `PWR` LED on, Ethernet link LEDs blinking, IP discovered on LAN (`192.168.68.83`), `scripts/bench.py status --host 192.168.68.83` returns `State: idle, Fault: none`, web UI loads at `http://192.168.68.83:80` (or on phone).
- **Status:** ✅ Done (2026-12-25) — IP `192.168.68.83`, API status live, web UI verified on phone & port 80 open on Windows.

### 2C. Digital Input (`DI1`–`DI4`) Wiring & Single-Wire Check
- **Terminal strip (bottom to top on board):** `COM`, `DGND`, `DI1`, `DI2`, `DI3`, `DI4`, `DI5`, `DI6`, `DI7`, `DI8`.
- **Instruction:**
  1. **5-second check:** Connect one short wire between `DGND` and `DI2` while watching `http://192.168.68.83` (or run `bench.py status`). Confirm `3-phase OK` turns `ON`. *(If it stays `OFF`, stop and check `COM` jumpering before wiring the rest.)*
  2. **Wire all 4 test inputs:**
     - `DI2` ↔ `DGND` ("3-phase OK" — easy to pull out for test #5)
     - `DI3` ↔ `DGND` ("Selector in AUTO" — easy to pull out for test #6)
     - `DI1` → loose wire (tap bare tip onto `DGND` = 10 L water meter pulse)
     - `DI4` → loose wire (leave open; hold onto `DGND` during runs = "Pump running")
- **What we check:** `bench.py status --host 192.168.68.83` shows `3-phase OK: True`, `Selector in AUTO: True`, `Pump running: False`, and tapping `DI1` to `DGND` increments `Water total` by `0.01 m³` (10 L).
- **Status:** ✅ Done (2026-12-25) — confirmed passive dry contacts work directly to `DGND` (`COM` unused); `DI2` (`3-phase OK`), `DI3` (`Selector in AUTO`), and `DI1` (`Water total` jumped to `0.07 m³` on tap) all verified.

### 2D. Controller Safety & Logic Bench Tests (`irrigation-bench.yaml`) — ✅ Done (2026-12-25)
Run with `D:\esphome-venv\Scripts\python.exe scripts\bench.py <cmd> --host 192.168.68.83`.

| # | Action | What we check (Expected result) | Status | Notes |
|---|---|---|---|---|
| 1 | Set `Zones at once` = `1` on web page. Run `bench.py run 1 200` | Relay 2 (Zone 1) clicks ON first; Relay 1 (Pump) clicks ON **3 s later** | ✅ Pass | Entered `opening valves`, staged relays cleanly |
| 2 | Within 10 s of pump relay, hold `DI4` to `DGND`. Tap `DI1` to `DGND` ~every 5 s (20 taps = 200 L) | Each tap adds 10 L; at 200 L Relay 1 turns OFF first, Relay 2 turns OFF **5 s later**; `State` returns to `idle` | ✅ Pass | `Last event: #1 all zones done`, `Fault: none`, `Water total: 0.14 → 0.39 m³` (hand-wire taps register multiple pulses per touch; `owed` refreshes every 5 s) |
| 3 | `run 1 200`, hold `DI4` to `DGND`, do **NOT** tap `DI1` | Fault `"no flow after pump start"` ~30 s after pump relay; both relays OFF; clear with `bench.py clear` | ✅ Pass | `#2 FAULT: no flow after pump start`; relays off cleanly |
| 4 | `run 1 200`, leave `DI4` **open** | Fault `"pump commanded but not running"` after 10 s; both relays OFF; clear with `clear` | ✅ Pass | `#3 FAULT: pump commanded but not running`; relays off & cleared cleanly |
| 5a | Start normal run (like #2, a few taps), then stop tapping `DI1` for > 20 s | Fault `"no flow while running"`; both relays OFF; clear with `clear` | ✅ Pass | `#8 FAULT: no flow while running` (entered `running` after 30 s prestart, then tripped cleanly after 20 s no-flow) |
| 5 | `run 1 200`, hold `DI4`, then **pull `DI2`** (grid lost). Wait, then reconnect `DI2` | Relay 1 OFF immediately, Relay 2 OFF after 5 s, `State` = `waiting for grid`; resumes after 3 min (180 s) when `DI2` restored | ✅ Pass | Paused for grid cut and auto-resumed cleanly after grid restored (events #9–#10) |
| 6 | During a run, **pull `DI3`** (selector left AUTO) | Fault `"selector left AUTO during a run"`; relays OFF; reconnect `DI3` and `clear` | ✅ Pass | `#13 FAULT: selector left AUTO during a run`; relays off & cleared cleanly |
| 6a | With `DI3` removed, run `run 1 200` | Refused: `Last rejected command` reports selector not in AUTO | ✅ Pass | `Last rejected command: selector is not in AUTO`; stayed `idle` |
| 7 | Set `Zones at once` = `3`. Run `runs 200 200 200 0 0 0` | Relays 2, 3, 4 click ON **1 s apart**, then Relay 1 (Pump) 3 s later | ✅ Pass | Tested via `runs 100 100 100 100 0 0`: Relays 2, 3, 4 staged 1 s apart, then pump |
| 8 | With `Zones at once` = `3`, run `runs 100 100 100 100 0 0` | Zones 1–3 run together; Zone 4 runs alone after they finish (never > 3 valves open) | ✅ Pass | Zones 1–3 finished, then Relay 5 (Zone 4) opened alone |
| 8a | With any fault latched, run `run 1 200` without clearing | Refused: `"fault latched: clear it first"` | ✅ Pass | Tested right after #3: `Last rejected command: fault latched: clear it first`, stayed `idle` |
| 9 | During a run, press **Stop all** on the web page | All relays OFF immediately, `State` = `idle` | ✅ Pass | Pressed Stop all on phone after auto-resume → stopped cleanly to `State: idle`, `Fault: none`, `owed: 0` (events #11–#12) |
| 10 | Unplug 24 V adapter mid-run, plug it back in | Reboots `idle` with all relays OFF; does **not** auto-restart the run | ✅ Pass | Unplugged mid-Zone 4; rebooted cleanly to `State: idle`, `Fault: none`, all relays OFF, `owed: 0` |

---

## Phase 3: Analog Input Module (`Waveshare Modbus RTU Analog Input 8CH`) & Farm Build

### 3A. Wire Analog Module & 4–20 mA Signal Generator — ✅ Done (2026-12-25)
- **Instruction:** Unplug 24 V power.
  1. Wire analog module `A+` → controller `RS485 A+`, `B-` → `RS485 B-`, `7~36V` → `24 V +`, `GND` → `24 V −`.
  2. Wire the **2-wire loop-powered** signal generator (`I+` / `Iout`) in series through differential inputs CH1 & CH2 (factory current jumpers left ON):
     `24 V + (Analog 7~36V)` → `Generator I+` → `Generator Iout` → `AI1+` → `AI1-` → `AI2+` → `AI2-` → `Analog GND`.
  3. Re-apply 24 V power and dial generator to `4.0 mA`.
- **What we check:** Analog module powers on; RS485 RX/TX LEDs blink; `bench.py status --host 192.168.68.83` prints valid `P1 loop current`, `P2 loop current`, `Pressure before filter`, and `Pressure after filter` (no Modbus timeout).
- **Status:** ✅ Done (2026-12-25) — RS485 worked first try (factory address `1`, `9600 8N1`); at `4.0 mA` idle: `P1 = 3933 µA (-0.03 bar)`, `P2 = 3918 µA (-0.04 bar)`.

### 3B. Flash Farm Firmware (`esphome/irrigation.yaml`) Over LAN — ✅ Done (2026-12-25)
- **Instruction:** Run `esphome upload irrigation.yaml --device 192.168.68.83` (enables pressure checks).
- **What we check:** OTA upload succeeds; board reconnects at `192.168.68.83` with pressure checks active.
- **Status:** ✅ Done (2026-12-25) — OTA flashed in 4.18 s (`irrigation.yaml`, `pressure_checks: true`).

### 3C. Pressure & RS485 Safety Tests — ✅ Done (2026-12-25)
Check step **3.1 while IDLE** (do not run 4 mA during a run — 0 bar with fast taps looks like a burst pipe). Run steps **3.2–3.5 during an active run** (`bench.py run 1 200`, `DI4` held, `DI1` tapped):

| # | Action | What we check (Expected result) | Status | Notes |
|---|---|---|---|---|
| 3.1 | **While IDLE:** set signal generator to `4 mA` and `12 mA`, check `bench.py status` | `4 mA` reads `0.00 bar` (~4000 µA); `12 mA` reads `~5.00 bar` (~12000 µA) on both P1 and P2 | ✅ Pass | `4 mA`: P1 `3933 µA` (`-0.03 bar`), P2 `3918 µA` (`-0.04 bar`); `12 mA`: P1 `11870 µA` (`4.92 bar`), P2 `11815 µA` (`4.88 bar`) |
| 3.2 | Set `6 mA` (~1.25 bar) and start a run | Runs normally with no pressure fault | ✅ Pass | `P1 = 1.20 bar`, `P2 = 1.18 bar`; completed cleanly (`#1 all zones done`, `Fault: none`) |
| 3.3 | Turn generator above `9.1 mA` (> 3.2 bar) during a run | Trips `"overpressure on P2"` after 5 s; all relays OFF | ✅ Pass | At `10 mA` (`3.63 bar`): `#2 FAULT: overpressure on P2`; all relays OFF & cleared cleanly |
| 3.4 | Turn generator below `3.5 mA` during a run | Trips `"pressure sensor P1 fault"` immediately; all relays OFF | ✅ Pass | At `0 µA`: `#3 FAULT: pressure sensor P1 fault (wire or sensor)` tripped immediately; cleared cleanly |
| 3.5 | Unplug RS485 `A`/`B` wires during a run | Trips `"no reply from the analog module"` after 10 s; all relays OFF | ✅ Pass | Unplugged RS485 > 10 s: `#5 FAULT: no reply from the analog module (RS485)` tripped cleanly & cleared |

---

## Phase 4: Pump-Room Screen (`M5Stack Tough`) + Fertiliser Scale Kit

| Step | Instruction | What we check | Status | Notes |
|---|---|---|---|---|
| 4.1 | Install WCH `CH343SER` driver (if needed), plug M5Stack Tough via USB-C, confirm home Wi-Fi in `secrets.yaml`, flash `esphome/irrigation-screen.yaml` | Upload succeeds; COM port recognized | ✅ Done | Recognized on `COM4` (`CH9102`, MAC `8c:4f:00:9a:94:54`); flashed cleanly; `AXP192` (`0x34`, Brightness=1.0), `ILI9342`, `CHSC6X` (`0x2E`), and Wi-Fi `Ziggo6253633` initialized |
| 4.2 | Inspect booted screen & swipe all 6 pages (`Status`, `Water`, `Zones`, `Run`, `Fertigation`, `Power`) | Screen lights up (AXP192 OK), touch responds, `Status` shows live controller state (not `"No link to controller"`) | ✅ Done | Fixed Tough hardware/UI issues in `irrigation-screen.yaml`: switched to `model: M5STACK`, `invert_colors: false`, `mirror_x: false`, set AXP192 `LDO3=3.3V` (`0x28=0xCF`) for full backlight brightness, switched `chsc6x` → `ft63x6` @ `0x2E` with `{0x5A, 0x5A}` boot init + `50 ms` polling, widened `STOP (hold)` button to `118 px`, added orange active highlights on Run page buttons. Verified crisp display, swipe, live link, and red FAULT popup + remote clear |
| 4.3 | On `Run` page: pick a zone + amount + **Confirm run**; then hold **STOP** for 2 s | Controller starts the run via encrypted UDP; holding STOP halts everything | ✅ Done | Verified manual run & 2 s STOP from Tough screen |
| 4.4 | Assemble M5Stack Scale Kit under a stiff board and connect to Tough Port A. Record `Fertiliser tank raw` empty and with 10 kg (10 × 1 L water bottles); update `scale_raw_empty` / `scale_raw_ref` / `scale_ref_kg` in `irrigation-screen.yaml`, re-flash, test **Tare** | Empty reads `~0.0 kg`, 10 kg reads `~10.0 kg`, Tare zeroes cleanly *(swap `scale_dout`/`scale_clk` if reading nothing)* | ✅ Done (Bench check) | Verified HX711 Weight Unit alive on Port A (`GPIO33`/`GPIO32` correct, no pin swap needed; raw ~`-304857` to `-302510`). Full 10 kg calibration deferred to Day 10 in India with real tank/board |
| 4.5 | **Before packing:** update `wifi_ssid` / `wifi_password` in `secrets.yaml` to the **farm Wi-Fi** and re-flash `irrigation-screen.yaml` | Screen compiled & flashed with farm Wi-Fi credentials | ⬜ Pending | |

---

## Phase 5: Storage Fan Relays (`2 × Sonoff 4CH Pro R3`)

| Step | Instruction | What we check | Status | Notes |
|---|---|---|---|---|
| 5.1 | Write ESPHome configs for `storage_fans_a` and `storage_fans_b` in `esphome/` | `esphome config` passes for both | 🔄 In Progress | |
| 5.2 | **Safety:** Disconnect 230 V completely. Set FT232 jumper strictly to **3.3 V** (never 5 V!). Wire `3.3V`, `GND`, `TX↔RX`, `RX↔TX`, hold onboard button while powering to enter flash mode, flash `storage_fans_a` and `storage_fans_b` | Both flash cleanly, connect to Wi-Fi, and all 4 relays click from each device's web page | ⬜ Pending | |
| 5.3 | **Before packing:** verify both have **farm Wi-Fi** credentials flashed | Ready for HA adoption on site | ⬜ Pending | |

---

## Phase 6: SenseCAP LoRaWAN Kit (`M2 Gateway` + `S2108` Soil Sensor)

| Step | Instruction | What we check | Status | Notes |
|---|---|---|---|---|
| 6.1 | Power on SenseCAP M2 gateway (EU868 hardware) and open its local web UI | Confirm the gateway accepts the **`IN865`** frequency plan *(verify while still returnable!)* | ✅ Done | Gateway IP `192.168.68.59` (EUI `2CF7F1108090000E`, MAC `2C-F7-F1-20-03-BF`): accepted **Channel Plan = India (IN865)** and **Mode = Local Network Server (ChirpStack)** at `http://192.168.68.59:8080` |
| 6.2 | Configure `S2108` via SenseCAP Mate app to **`IN865`** (5–10 min test uplink) and register it on the M2 gateway's built-in ChirpStack Local Network Server | Gateway receives `S2108` soil moisture, temperature, and EC uplinks locally over `IN865` and publishes MQTT payload | ✅ Done | Verified live OTAA join & decoded uplink over **IN865 (`866.785 MHz`, `CRC_OK`, `rssi -10 dBm`, `snr 13.5`)**: `soil_temp_c: 20.69`, `soil_moisture_pct: 0`, `soil_ec_ds_m: 0`, `pore_ec_ds_m: 0`, `permittivity: 0.99`. DevEUI `2cf7f1c064900807` (AppKey kept out of git). Decoder saved in `addons/chirpstack/s2108-decoder.js` |

---

## Phase 6B: Farm Role-Based App (`addons/farm_app/` — PWA + HA Local Add-on)

| Step | Instruction | What we check | Status | Notes |
|---|---|---|---|---|
| 6B.1 | Build FastAPI backend (`addons/farm_app/app/`) with SQLite WAL ledgers (`water_log`, `fertigation_log`, `soil_log`, `audit_log`), editable fertiliser catalog, PBKDF2-SHA256 + HMAC session auth, 4 server-enforced roles (`admin`, `controller`, `caretaker`, `viewer` with per-zone scoping), and async Home Assistant REST bridge with Demo Mode fallback | Clean module structure; Bearer + HttpOnly cookie auth; zero secrets in repo | ✅ Done (2026-12-26) | `addons/farm_app/data/` added to `.gitignore` |
| 6B.2 | Build 100% offline-ready mobile PWA (`addons/farm_app/app/static/`): zero external CDN dependencies, custom SVG charts for Water (L/day), Fertigation by fertiliser type (kg) + searchable ledger, Soil Moisture (%), Soil Temp (°C), Soil EC (dS/m), role-aware tabs (`Now`, `Control`, `Charts`, `Settings`, `Account`) | Installable via "Add to Home Screen"; Overall Farm & Zone 1–6 filtering | ✅ Done (2026-12-26) | Works offline on rural farm Wi-Fi |
| 6B.3 | Package for both Moradabad HAOS Local Add-on (`config.yaml`, `Dockerfile`, `run.sh`) and UGREEN NAS Docker (`docker-compose.yml`, `README.md`) | `yamllint addons/farm_app` passes with 0 errors | ✅ Done (2026-12-26) | Auto-uses `SUPERVISOR_TOKEN` on HAOS; `HA_URL` + `HA_TOKEN` on NAS Docker |
| 6B.4 | Run automated RBAC, zone-isolation, fertiliser catalog, and password tests (`tests/test_farm_app.py`) | All 5 test suites pass; strict `403` enforcement verified across all 4 roles | ✅ Done (2026-12-26) | 5/5 passed in `.venv` (`pytest -v tests/test_farm_app.py`) |
| 6B.5 | Deploy farm packages (`irrigation.yaml`, `pump.yaml`, `s2108_soil.yaml`, `notifications.yaml`), dashboards, and `addons/farm_app` as a real HAOS Local App (`/local_apps/farm_app`) on NAS HAOS VM (`192.168.68.82`) | `ha core check` passes; `local_farm_app` builds & starts; `/api/status` returns `mode: ha, ha_connected: True` via `SUPERVISOR_TOKEN` | ✅ Done (2026-12-26) | Live at `http://192.168.68.82:8099`; reading real HA entities (`season_factor: 0.32`). Note: HA 2026.2+ uses `/local_apps/` and **Settings → Apps** |
| 6B.6 | Add Waveshare controller (`192.168.68.88`) to HA ESPHome integration & verify live desk telemetry/control in Farm App | Live P1/P2/flow/valves appear in `http://192.168.68.82:8099` and Run/Stop triggers controller | ⬜ Pending | Ready for user to add ESPHome integration in HA UI |
| 6B.7 | Install Tailscale HA App (`a0d7b954_tailscale`) on HAOS VM + build native Android `farm-control.apk` (`android/farm_app/`) with 1.5 s Local Wi-Fi → Tailscale auto-fallback + GitHub Actions APK workflow | `/api/health` returns `200 OK`; `farm-control.apk` **v1.0.2** (2.4 MB, dynamic `systemBars` + `displayCutout` + `IME` safe-area insets for all Android screens, CSV file-chooser support, monochrome dark slate header) built & hosted on HA | ✅ Done (2026-12-27) | Direct phone install via `http://192.168.68.82/local/farm-control.apk` or `http://100.73.41.80/local/farm-control.apk` (also in `exports/farm-control.apk`) |
| 6B.8 | Upgrade Farm Control App to **v1.1.0**: dynamic 3–6 h forecast animated sky backdrop (`weather_fx.js`), surveyed interactive Farm Map (`farm_map.js`) with humidity gradient & bottom-to-top clipped moving water fill, Litres/Time + multi-zone fertigation (`kg`/`L`) progress tracking, per-zone sensor/S2108 override, and Admin "View As" role switcher | `pytest -v tests/test_farm_app.py` (8/8 passed); `yamllint` 0 errors; deployed & verified live on `192.168.68.82:8099` (`weather.home` 7.6°C / 82% RH / `sky: rain`, 6 hourly + 4 daily slots; View-As viewer scoped strictly to `['1', '2']`) | ✅ Done (2026-12-27) | Ready to preview on phone (`farm-control.apk`) via both Wi-Fi & 5G Tailscale |
| 6B.9 | Upgrade Farm Control App to **v1.2.0**: unified **"+ Add Zone" Per-Zone Run Builder** (`POST /api/control/run-plan`) — restricted to **one nutrient per run** (single-tank safety) with per-zone custom water (Litres or Time), per-zone custom dose (`0` = water-only), and 1-tap "Copy 1st to All" shortcut | `pytest -v tests/test_farm_app.py` (9/9 passed); `yamllint` 0 errors; deployed live to `192.168.68.82:8099` (`version: 1.2.0`) | ✅ Done (2026-12-27) | Per-zone map waves distinguish fertigated (teal-gold) vs water-only (sky-blue) zones in the same cycle |
| 6B.10 | Add **12-Valve Subzone Control (`Z1a/Z1b` … `Z6a/Z6b`, 0.2 ha each)** across controller firmware (`esphome/irrigation_logic.h` + `esphome/irrigation.yaml` driving `Z1a..Z6a` on board `R2–R7` and `Z1b..Z6b` on Waveshare **Modbus RTU Relay 8CH** RS485 addr `2` coils `0..5`) + Farm Control **v1.3.0** (`6 Zones \| 12 Subzones` map toggle, exact geometric `a`/`b` half polygons, `Whole / a only / b only / Split a/b` Run Builder) | `esphome config irrigation.yaml` valid; C++ `logic_test.cpp` (`g++ -Wall -Wextra -Werror`) **all passed**; `pytest` **17/17 passed**; deployed live on `192.168.68.82:8099` (`version: 1.3.0`) | ✅ Done (2026-12-27) | Defaults to whole-zone control (`both`); splits into `a`/`b` automatically when a subzone is targeted or toggled. Re-flash board once Relay 8CH arrives |
| 6B.11 | Add **Crop Fertigation Schedules & Advisor (`v1.4.0` → `v1.4.1`)**: pre-loaded **Watermelon — Open Field (Moradabad Zaid)** 80-day 5-stage schedule (`crops.py`), CSV upload & downloadable template, Admin **Delete Schedule** button, per-zone/subzone crop + sowing date tagging, automatic `0.5×` subzone dose/water scaling, subzone-isolated `fertigation_log` tracking (`subzones` column), `+ Add Z<n>a/b` Run Builder shortcut, and due/overdue single-nutrient suggestions with 1-tap **Load into Run Builder** | `pytest -v tests/test_farm_app.py` (**10/10 passed**, 39/39 total); deployed live on `192.168.68.82:8099` (`version: 1.4.1`) | ✅ Done (2026-12-27) | Feeding `Z4a` only advances `Z4a` (leaving `Z4b` independent); Admin can delete any saved crop schedule cleanly from Settings |
| 6B.12 | Redesign Farm Control App (**v1.5.0**) with **Desktop Left Sidebar Navigation** (with nested 1-click subcategory links), **Subcategory Tabs** across Control (`Run Builder`, `Soil Spot-Check`), Analytics (`Water`, `Fertigation`, `Soil Health`), and Settings (`Crops & Schedules`, `Schedule & Pump`, `Zones & Sky`, `Catalog & Users`, `Audit Log`) on both Web & Mobile, **Precision Agritech Dark Slate** palette (`#0b0e14` architectural surfaces, `tabular-nums`, refined botanical map & chart colors), and crisp Lucide-style stroke SVG icons (zero emojis) | `pytest -v tests/test_farm_app.py` (**10/10 passed**); deployed live on `192.168.68.82:8099` (`version: 1.5.0`, `state: started`) | ✅ Done (2026-12-27) | Mobile keeps thumb-friendly bottom nav + compact subcategory pill bar; Web uses 236px left sidebar |
| 6B.13 | Upgrade **Farm Control (`v1.6.0` → `v1.6.3`)** with **Interactive Zoomable Analytics** (`charts.js`), **Multi-Select Filters** (`?zones=1,3,5` + Nutrient & Soil Metric chips), **Monochrome Architectural UI**, **Visible Web/APK Versions**, and **Bottom-Docked Mobile Subcategory Tray** directly above the mobile bottom nav | `pytest -v tests/test_farm_app.py` (**10/10 passed**); deployed live on `192.168.68.82:8099` | ✅ Done (2026-12-27) | Zero external chart CDNs — 100% offline interactive SVG analytics |
| 6B.14 | Add **Per-Subzone Crop Labels (`crop_a` / `crop_b`, ~0.5 acre each) & Multi-Subzone Acreage Block Tagging (`v1.7.0`)**: `POST /api/crops/plantings/batch` lets farmers tag any 0.5-acre increment (e.g. `Z1a + Z1b + Z2a` = ~1.5 acres) in one tap with live acreage summary, independent `a`/`b` crop inputs in Zones & Sky, and automatic map splitting whenever `crop_a != crop_b` | `pytest -v tests/test_farm_app.py` (**10/10 passed** incl. 1.5-acre batch & split subzone tests); deployed live on `192.168.68.82:8099` (`version: 1.7.0`) | ✅ Done (2026-12-27) | Doses auto-scale (`1.0×` whole zone + `0.5×` single subzone) for exact 1.5-acre blocks |

---

## Phase 7: Pre-Build 24 V Panel & Final Pre-Trip Checks

| Step | Instruction | What we check | Status | Notes |
|---|---|---|---|---|
| 7.1 | Mount & wire 24 V side inside the Noark PHS 36T enclosure (Mean Well HDR-60-24, Vemer TMC 40/24 + WAGO 2002-1611 fuse terminal with 2 A time-lag fuse, Finder relay, Waveshare controller, analog module, WAGO 2002-1201 terminals with `a`/`b` jumpers) | Every wire ferruled and labelled to match spec I/O map; continuity & polarity verified | ⬜ Pending | |
| 7.2 | Back up `esphome/secrets.yaml` to password manager; install HA Companion app + Tailscale on all phones; check packing list in `docs/india-trip-plan.md` | All pre-trip items ticked off | ⬜ Pending | |
