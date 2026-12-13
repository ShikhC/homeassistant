# Farmhouse Security on Home Assistant — Design

**Date:** 2026-10-12
**Status:** Approved in conversation, pending written review
**Revised:** 2026-12-12. The siren is 220 V on the house inverter; the
7.5 hp pump is controlled by the pump-room irrigation controller
(`2026-12-12-drip-irrigation-design.md`), with the BASIC-ZB1GSP `pump` as a
remote kill switch; the 2 hp house pump is added (§6); the storage fans
move to 2 × 4CH Pro R3; new sensors in §2.1 and §4.
**Owner:** schowdhary

## 1. Purpose

Turn the existing Home Assistant OS install on the HP ProDesk into a security
system for a two-floor farmhouse in India, using Sonoff Zigbee hardware already
purchased, a 120 dB wired siren already owned, a 3-phase 7.5 hp submersible
irrigation pump, and cameras to be bought later.

Success means:

- Doors opened while armed sound the siren within 2 s, light every floodlight,
  and push a critical notification to every phone.
- A person approaching any side of the house after dark turns on that side's
  floodlight, and the event is logged.
- The 2 hp house pump can be started and stopped from a phone from
  anywhere, auto-stops on a timer and on dry running, and reports whether it
  is actually running. The 7.5 hp irrigation pump can be stopped from a
  phone (kill switch); starting it belongs to the irrigation controller.
- Grid loss and restoration at the farm are reported to phones.
- Everything degrades safely: wall switches keep working without Home
  Assistant, and both pumps' manual starters still work.

Not in scope: comfort automations, voice assistants, Frigate NVR (deferred, see
§9), anything requiring cloud subscriptions.

## 2. Hardware

### 2.1 Owned

| Device | Qty | Zigbee role |
|---|---|---|
| Sonoff PoE Dongle Max (EFR32MG24 + ESP32) | 1 | Coordinator, Ethernet, USB-powered |
| MINI-ZB2GS (Mini One, 2-gang, 16 A) | 6 | Router |
| MINI-ZB1GS (Mini One, 1-gang, 16 A) | 3 | Router |
| ZBMINIR2 | 4 | Router |
| BASIC-ZB1GSP (DIN rail, 32 A, energy metering) | 2 | Router |
| SNZB-03PR2 SenseGuard presence | 4 | End device, battery |
| SNZB-04PR1 door/window with tamper | 4 | End device, battery |
| SNZB-04P door/window | 4 | End device, battery |
| SNZB-02WD temperature/humidity, IP65 | 2 | End device, battery |
| SNZB-01P wireless button | 2 | End device, battery |
| Aqara SJCGQ11LM flood sensor | 1 | End device, battery |
| 4CH Pro R3 (Wi-Fi, 4 relays, no wall-switch inputs) | 4 | Not Zigbee; ESPHome over Wi-Fi |
| THR320D (Wi-Fi, sensor port) + MS01 soil probe + RL560 5 m extension | 3 + 4 + 4 | Not Zigbee; see the irrigation spec |
| POWR320D (Wi-Fi, energy metering) | 1 | Not Zigbee; spare (or a geyser) |
| SWV-ZF2E Hydro Duo tap timer | 1 | End device, battery; kitchen garden |
| Small wired siren (GSM-alarm type, 5.3 × 4.8 cm), 220 V | 1 | Not Zigbee; indoor or caretaker-quarters sounder, in parallel with the main siren |
| HP ProDesk 600 G3 (i5-6500T, 8 GB, HAOS) | 1 | Server |
| Whole-house inverter (G+1, control centre, pump-room control panel) | 1 | Backup power |

Irrigation-only items (controller, sensors, LoRaWAN kit, M5Stack) are in
the irrigation spec §5 and §8.

### 2.2 To buy

| Item | Purpose | Note |
|---|---|---|
| UPS with USB, ~600–1100 VA (APC BX600C-IN / BX1100C-IN class), plugged in behind the inverter | Rides through the inverter's changeover; clean host shutdown via NUT if the inverter battery runs out | Required for Phase 1. Grid-down now comes from the irrigation controller (§5.4) |
| MANUAL–OFF–AUTO selector, E-STOP, interposing relay for the 2 hp starter | 2 hp pump integration (§6) | Electrician supplies |
| Zigbee 3-phase CT-clamp energy meter, Zigbee2MQTT-supported (Tuya PC321-Z-TY class) | Per-phase energy on the 7.5 hp feed | Optional now: protection moved to the phase-failure relay and the irrigation controller |
| 4 weather hoods | SNZB-03PR2 are indoor units; mount under eaves in hoods | Phase 1 |
| 4 PoE cameras with on-camera person detection + PoE switch/NVR | Phase 4 | Brand decided at purchase; must expose a person-detected event to HA (Hikvision AcuSense via hikvision_next, or TP-Link VIGI) |
| Standalone solar LED floodlights with motion sensors | Far corners of the 10 acres | Not HA-controlled; conduits laid for cabling later |
| Main outdoor siren: 220 V electronic hooter or motor siren, audible over several hundred metres | Roof, under cover | Phase 2; switched by the `siren` ZBMINIR2 on the inverter circuit |

### 2.3 Device budget

Every relay output and sensor is accounted for here; `docs/device-inventory.md`
is the living copy and is updated whenever a device is assigned, paired, or
bought. Fans switch through the relay in series with the existing wall
regulator, so HA gives on/off and the regulator keeps speed control.

Fans: five in the ground-floor storage, two on the first floor (living,
bedroom). The storage fans are switched individually by 2 × 4CH Pro R3
flashed with ESPHome, with the two SNZB-01P buttons by the storage door as
wall controls (through HA) and the 4CH Pro's own buttons as the fallback.

| Resource | Owned | Needed | Spare / (short) |
|---|---|---|---|
| Zigbee relay outputs (6×ZB2GS=12, 3×ZB1GS=3, 4×ZBMINIR2=4, 2×DIN=2) | 21 | 21 (8 exterior, 5 interior lights, 2 fans, storage lights, stairwell, roof, siren, 7.5 hp kill, 2 hp pump) | 0 |
| Wi-Fi relay outputs (4 × 4CH Pro R3 = 16) | 16 | 5 storage fans | 11 (2 boards spare or returned; 3 spare outputs) |
| Presence sensors SNZB-03PR2 | 4 | 4 (one per side) | 0 |
| Door sensors SNZB-04PR1 + SNZB-04P | 8 | 6 (4 house doors, pump room, balcony) | 2 |
| Coordinator | 1 | 1 | 0 |

Candidate for future extras: a presence sensor in the storage.

## 3. Software architecture

```
Phones (Companion app) ──Tailscale──▶ Home Assistant OS (HP ProDesk, on UPS behind the inverter)
                                        ├─ Mosquitto (MQTT broker)
                                        ├─ Zigbee2MQTT ──tcp://dongle:6638──▶ PoE Dongle Max ──Zigbee──▶ Zigbee devices (§4)
                                        ├─ ESPHome ──LAN──▶ irrigation controller (pump room), 2 × 4CH Pro R3, M5Stack Tough
                                        ├─ SonoffLAN (HACS) ──Wi-Fi──▶ THR320D + MS01
                                        ├─ LoRaWAN (SenseCAP M2, IN865) ──▶ S2108
                                        ├─ NUT ──USB──▶ UPS
                                        ├─ Tailscale
                                        ├─ HACS → Mushroom cards
                                        └─ Phase 4: camera integration → person binary_sensors
```

- **Zigbee stack:** Zigbee2MQTT, chosen over ZHA because MINI-ZB1GS/ZB2GS,
  SNZB-03PR2 and BASIC-ZB1GSP are fully supported there today while ZHA still
  needs quirks.
- **Coordinator:** Dongle Max in Coordinator mode (its web console), Ethernet
  with DHCP reservation, USB power from the UPS. Z2M adapter `ember`, port
  `tcp://<dongle-ip>:6638`. Mounted at ceiling height between kitchen and
  living room.
- **Zigbee channel:** 15, 20 or 25 chosen at setup to avoid the farm's Wi-Fi
  channel. Network key generated, `permit_join: false` after pairing.
- **Remote access:** Tailscale add-on. HA internal URL set to the Tailscale
  MagicDNS name so notification links and snapshots open from anywhere.
- **Notifications:** Companion app push; a `notify.security_phones` group fans
  out to every phone. Alarm triggers use critical/high priority.
- **Caretaker access (2026-12-12):** a separate non-admin HA user with its
  own dashboard and alarm code. Tailscale shares only the HA machine with the
  caretaker's account. The caretaker's phone joins `notify.security_phones`.

  | Area | Caretaker |
  |---|---|
  | Alarm | Arm and disarm with their own code |
  | Lights and fans | Yes |
  | 2 hp pump | Start and stop |
  | Irrigation | See status, run a zone by hand, stop everything |
  | Schedules, fertigation doses, safety settings | No; owner only |

- **Config style:** HA packages, one file per phase (§7). Dashboard in YAML
  mode. Everything version-controlled in this repo and pulled onto the box from
  GitHub via `scripts/apply.sh`.

## 4. Device placement and naming

Zigbee2MQTT friendly names are fixed here so YAML can reference entity ids
before pairing. Two-gang switches expose `switch.<name>_l1` and `_l2`.

| Friendly name | Device | Location | l1 / state | l2 |
|---|---|---|---|---|
| `ext_north` | ZB2GS | Exterior north | porch light | floodlight |
| `ext_east` | ZB2GS | Exterior east | porch light | floodlight |
| `ext_south` | ZB2GS | Exterior south / balcony | porch light | floodlight |
| `ext_west` | ZB2GS | Exterior west | porch light | floodlight |
| `living` | ZB2GS | Living room | light | fan |
| `bedroom` | ZB2GS | Bedroom | light | fan |
| `kitchen` | ZB1GS | Kitchen | light | |
| `storage_fans_a` | 4CH Pro R3 (ESPHome) | Storage | l1–l4: fans 1–4 | |
| `storage_fans_b` | 4CH Pro R3 (ESPHome) | Storage | l1: fan 5; l2–l4 spare | |
| `toilet_first` | ZB1GS | First-floor toilet | light | |
| `bathroom_ground` | ZB1GS | Ground bathroom | light | |
| `storage` | ZBMINIR2 | Storage | lights | |
| `stairwell` | ZBMINIR2 | External stairwell | light | |
| `roof` | ZBMINIR2 | Roof | light | |
| `siren` | ZBMINIR2 | Indoors, near the roof siren | 220 V roof siren + small indoor siren in parallel, inverter circuit | |
| `pump` | BASIC-ZB1GSP | Pump room, 7.5 hp starter | kill switch in series in the AUTO path | |
| `pump_2hp` | BASIC-ZB1GSP | Pump room, 2 hp starter | AUTO path of the coil circuit | |
| `pump_meter` | 3-phase meter (optional) | Pump room | per-phase V/A/W, kWh | |
| `presence_north` … `presence_west` | SNZB-03PR2 ×4 | Under eaves, each side | occupancy, illuminance | |
| `door_storage` | SNZB-04PR1 | Storage door (ground) | contact, tamper | |
| `door_main` | SNZB-04PR1 | Main first-floor door | contact, tamper | |
| `door_stairs` | SNZB-04PR1 | Stairwell ground door | contact, tamper | |
| `door_roof` | SNZB-04PR1 | Roof door | contact, tamper | |
| `door_pump_room` | SNZB-04P | Pump-room mesh door | contact | |
| `door_balcony` | SNZB-04P | Balcony door | contact | |
| `flood_pump_room` | Aqara SJCGQ11LM | Pump-room extension floor | water leak | |
| `climate_pump_room` | SNZB-02WD | Pump-room electrical room | temperature, humidity | |
| `storage_buttons_a`, `storage_buttons_b` | SNZB-01P ×2 | By the storage door | single / double / long press | |
| `garden_tap` | SWV-ZF2E | Kitchen garden tap | two watering zones | |

Fans: five in the ground-floor storage (individually switched), two on the
first floor (living, bedroom). A `fan.storage_all` group lets the dashboard
and automations treat the five storage fans as one. The storage fans'
ESPHome firmware names its switches `l1`–`l4`, so their entities are
`switch.storage_fans_a_l1` … `switch.storage_fans_b_l4`.

HA areas: Exterior North/East/South/West, Living Room, Bedroom, Kitchen,
Toilet, Ground Bathroom, Storage, Stairwell, Roof, Pump Room, Utility.

The siren ZBMINIR2 runs in detached-relay mode so its wall-switch input cannot
silence the siren; the input is left free for an optional wired panic button.

## 5. Security behaviour

### 5.1 Alarm panel

HA `manual` alarm_control_panel, entity `alarm_control_panel.farm`.

| Setting | Default | Adjustable from System view |
|---|---|---|
| Code | 4-digit, required to disarm only | changed in YAML |
| Arming (exit) delay, Armed Away | 30 s | yes |
| Entry (pending) delay | 30 s on `door_main` only; all other sensors instant | yes |
| Trigger (siren) time | 180 s, then panel returns to previous armed state | yes |
| Modes | disarmed, armed_home, armed_away | |

Helpers: `input_boolean.bypass_door_<name>` ×4, `input_boolean.siren_on_person`,
`input_number.entry_delay`, `input_number.siren_duration`,
`input_text.last_security_event`.

### 5.2 Response matrix

| Event | Disarmed | Armed Home | Armed Away |
|---|---|---|---|
| Door opens (not bypassed) | log | trigger panel | trigger panel |
| Tamper on any sensor | notify | notify + trigger | notify + trigger |
| Exterior presence after dark | floodlight that side 3 min, log | floodlight + notify | floodlight + notify; trigger if `siren_on_person` and camera person-confirmed within 30 s (Phase 4) |
| Panel → triggered | | siren on, all floodlights on, critical push, log | same |
| Panel leaves triggered | | siren off, floodlights resume normal rule | same |
| Disarm | siren off immediately | | |

### 5.3 Lighting

- Porch lights (all `ext_*_l1`): on at sun elevation < 0°, off at > 0°.
- Floodlights (`ext_*_l2`): on when that side's presence is detected and sun
  is below horizon; off 3 min after presence clears unless the panel is
  triggered. Timer per side.

### 5.4 Health and power

- Battery < 20 % on any device: one daily digest notification at 09:00.
- Any Zigbee device unavailable > 30 min: notify.
- Grid down: the irrigation controller (on the inverter) reports 3-phase
  lost on its phase-relay input for ≥ 60 s: "Grid down at farm". Back:
  "Grid restored after N min". The UPS sits behind the inverter and no
  longer sees grid cuts.
- UPS on battery (the inverter itself has failed or run flat) ≥ 60 s:
  notify. UPS charge < 20 % while on battery: notify, then host shutdown
  at 10 %.

### 5.5 Logging

Every event in §5.2 and §5.4 calls `script.security_log` which writes a
`logbook.log` entry with name `Security` and updates
`input_text.last_security_event`. The dashboard shows the last 24 h filtered
to that name.

## 6. Pump control and protection

### 6.1 The 7.5 hp irrigation pump

Started and protected by the pump-room irrigation controller; see
`2026-12-12-drip-irrigation-design.md` §5–6. The BASIC-ZB1GSP `pump` stays
in the starter's AUTO path **in series** with the controller's interposing
relay, as a remote kill switch: off always stops the motor, on only permits
a run the controller also commands. `power_on_behavior: previous`, so a
deliberate kill survives a power cut and a permit doesn't block guarded
auto-resume. A phase-failure relay is in series with the coil in every
mode. Wiring: `docs/wiring/pump-starter.md`.

### 6.2 The 2 hp house pump

- BASIC-ZB1GSP `pump_2hp` in the 2 hp starter's coil circuit through its own
  MANUAL–OFF–AUTO selector, with E-STOP and overload in series in both
  paths (same pattern as `docs/wiring/pump-starter.md`). A 415 V coil needs
  an interposing relay; never 415 V through the BASIC.
- `power_on_behavior: off`: a grid or generator return never restarts the
  motor.
- The 2 hp never feeds the drip, and HA never runs both pumps at once.

| Rule | Detail |
|---|---|
| Start | Phone tap sets `switch.pump_2hp` on and starts `timer.pump_2hp_run` (default `input_number.pump_2hp_run_minutes`, 30) |
| Timer end | pump off, notify "2 hp pump stopped after N min" |
| Start verification | If `sensor.pump_2hp_power` < 50 % of its normal running power 15 s after start: off, notify "2 hp pump did not start" |
| Running state | `binary_sensor.pump_2hp_running` = power above the start threshold |
| Dry run | Power falls below the dry-run threshold for 10 s while running: off, notify, latch `input_boolean.pump_2hp_fault` |
| Energy | Z2M energy sensor → utility_meter daily and monthly |
| Later | Overhead-tank float or level sensor → automatic filling, including on generator |

Thresholds are set after a week of real power readings.

### 6.3 Package

`config/packages/pump.yaml` (tests: `tests/test_pump_package.py`). Scripts:
start the 2 hp (refused while a fault is latched or the 7.5 hp runs), stop
it, reset its fault, and block the 7.5 hp. The 7.5 hp kill switch is only
ever turned **off** by HA; allowing it again is a person's tap on
`switch.pump`, and a test checks nothing in the package turns it on. If the
7.5 hp starts while the 2 hp runs, the 2 hp is stopped. Every change of the
kill switch is announced. Settings to enter after a week of readings:
normal running power (start check = half of it) and the dry-run threshold
(0 = off).

## 7. Repository and configuration layout

```
homeassistant/
  README.md
  install-log.md
  docs/
    superpowers/specs/2026-10-12-farm-security-ha-design.md
    superpowers/specs/2026-12-12-drip-irrigation-design.md
    wiring/pump-starter.md
    wiring/siren.md
    shopping-list.md
    device-inventory.md          living owned / assigned / paired / spare table
  config/                        mirrors HA /config, applied by scripts/apply.sh
    configuration.yaml           packages: !include_dir_named packages, lovelace yaml dashboard
    packages/
      alarm.yaml
      perimeter_lights.yaml
      notifications.yaml
      power.yaml
      pump.yaml                  2 hp pump and the 7.5 hp kill switch
      irrigation.yaml            irrigation phase, see the irrigation spec §7
      zigbee_health.yaml
      cameras.yaml               Phase 4 hooks
    dashboards/security.yaml
  addons/
    zigbee2mqtt/configuration.yaml
    mosquitto.md  nut.md  tailscale.md  hacs.md
```

Each package is self-contained (helpers, templates, automations, scripts for
that feature). A failing package disables only its feature.

## 8. Dashboard

YAML-mode dashboard `security`, Sections layout, Mushroom cards, phone-first,
five views as bottom tabs:

1. **Security** (default): Mushroom alarm card; chips for last event, UPS,
   offline count; four door cards (contact, tamper badge, battery); four
   perimeter cards (presence, porch, flood); siren card with hold-to-activate
   and a Silence button; filtered logbook, 24 h.
2. **Home**: lights by Ground, First, Stairs & Roof; a Storage fans section
   with the five fans as tap-to-toggle tiles plus "all storage fans on/off";
   living and bedroom fans sit with their room lights.
3. **Pumps**: 2 hp start/stop, run-timer slider, running/fault state, live
   W, today/month kWh, run history, fault reset; 7.5 hp kill switch and grid
   status. Irrigation gets its own view (irrigation spec §7).
4. **System**: UPS charge/load/runtime; Zigbee devices sorted offline first
   then battery ascending with LQI; backups and update status; alarm settings
   (entry delay, siren duration, bypass toggles, siren-on-person,
   pump run minutes).
5. **Cameras** (Phase 4): 2×2 live tiles with person badge.

Built so far (2026-12-13): the **Irrigation** view (state and fault, power,
AUTO, pump and filter chips, flow, pressure, water today and target, Stop
all, the six zones with valve and litres owed, a manual run by zone and
litres preset, 24 h pressure and flow graphs and the event log) and the
**Pumps** view (2 hp start, stop, timer, run time, energy; 7.5 hp status
and Block). Owner-only controls live in a separate **Farm settings**
dashboard with `require_admin: true`, so the caretaker never sees it:
clearing faults, the schedule and May-peak litres, soil feedback and its
cap, fertigation, the controller's stored settings and safety thresholds,
allowing the 7.5 hp again, and the 2 hp thresholds and fault reset.
`tests/test_dashboards.py` checks every entity shown exists and that the
caretaker's dashboard has no owner-only action.

## 9. Phases

| Phase | Delivers | Depends on |
|---|---|---|
| 1 Core | Mosquitto, Z2M over TCP, all 22 devices paired and named, areas, Tailscale, notify group, NUT + UPS, HACS + Mushroom, README | UPS purchased |
| 2 Security | alarm, perimeter_lights, notifications, zigbee_health, power packages; siren wiring; dashboard views Security/Home/System | Phase 1, inverter circuit to the siren, main roof siren |
| 3 Pumps and irrigation | pump package (2 hp, 7.5 hp kill switch); irrigation controller, sensors and `irrigation` package per the irrigation spec; Pumps and Irrigation views | Phase 1, electrician, Jain install, pump test |
| 4 Cameras | camera integration, person sensors wired into §5.2, Cameras view, snapshot in notifications | Phases 1–2, cameras + PoE switch |

Frigate on the HP ProDesk is deliberately deferred: the HD 530 iGPU handles
one or two detect streams, not four, and on-camera detection removes the need.

## 10. Delivery and verification

- Files are authored here and pushed to the user's GitHub. On the box the
  Terminal & SSH add-on runs `git pull` and `scripts/apply.sh`, which copies
  `config/` into place and installs the Z2M file only before Z2M's first
  start. The user then runs Check Configuration and restarts. Samba is not
  used (blocked by the user's device compliance policy). Add-ons follow the
  step files in `addons/`. No tool in this repo ever contacts the HA instance.
- Before handover each phase's `config/` is validated locally with
  `hass --script check_config` in a Python venv on the Mac.
- Feedback loop: when state is needed, the user downloads a specific export
  (Z2M device list, `home-assistant.log`, dashboard raw YAML) into `exports/`
  in this repo.
- Each phase ends with a physical test list, for example:
  - Armed Away, open `door_storage`: siren ≤ 2 s, floodlights on, critical
    push on all phones, siren off at 180 s, panel back to Armed Away.
  - Armed Away, open `door_main`: 30 s pending with push, then as above.
  - Disarm with code: siren off ≤ 2 s.
  - Walk past `presence_east` after dark: east floodlight on, off 3 min later.
  - Cut the grid at the main switch: "Grid down" push within 90 s;
    restore: "Grid restored".
  - Start the 2 hp from the phone: power reading rises above the start
    threshold; close its suction valve with the electrician present: off
    within 15 s, fault latched, push.
  - 7.5 hp: the irrigation spec §14 acceptance list.

## 11. Risks and open items

- SNZB-04PR1 Zigbee2MQTT support is not confirmed on the device database;
  the predecessor SNZB-04P is. If unsupported at pairing time, an external
  converter is added to Z2M (small, Phase 1).
- SNZB-03PR2 is an indoor sensor; outdoor life under hoods is untested. If
  false triggers or weather failures occur, replace with outdoor mmWave units
  in Phase 4 alongside cameras.
- Both sirens must be 220 V AC to share the ZBMINIR2 output; confirm the
  small siren's label. A motor siren is loud enough to wake the village, so
  tune entry delay and bypasses before connecting it.
- Tailscale requires working internet at the farm; the modem must be on the
  UPS. Push notifications also require the server to reach the internet. A
  4G backup line and an outside check that alerts when the farm goes silent
  (healthchecks.io class) were considered on 2026-12-12 and deferred; until
  then a broadband outage silences every alert.
- Pump wiring must be done by a licensed electrician; this design describes
  intent, not a certified drawing.
