# Drip Irrigation and Pump Control — Design

**Date:** 2026-12-12
**Status:** Agreed in conversation. Pump-test figures (§3.3) and Jain's
revised bill (§3.4) are pending; every value marked **TBD** waits on them.
**Owner:** schowdhary
**Related:** `2026-10-12-farm-security-ha-design.md` (house, security,
2 HP pump). This document replaces that spec's control of the 7.5 hp pump.

## 1. Purpose

Automate drip irrigation and fertigation on the fixed 2.40 ha (about 6 acre) parcel from Home Assistant,
with every protection for pump and pipes enforced on a wired controller in
the pump room, not over the network.

Success means:

- Each zone gets its daily volume, measured by a water meter, without
  anyone at the starter. Water missed during a power cut is run when power
  returns.
- The 7.5 hp pump never runs with every valve closed, on two phases, with no
  flow, or into a burst pipe, even if Home Assistant (HA) or the network is
  down.
- Fertiliser doses are measured by weight and can never run away.
- Everything degrades to manual: the starter's MANUAL position and the
  solenoid valves' manual-open screws irrigate with no electronics at all.

Not in scope: organic brews through the drip (applied by hand), solar
pumping (provisions only, §4), phase 2 automation beyond spare capacity.

## 2. Site and water

| Item | Value |
|---|---|
| Land | 10 acres near Moradabad, UP. Loam, pH 7.1, slope about 1.6° (open-data land report, 18 Nov 2026) |
| Drip parcel | Fixed 2.40 ha, south-west of a straight line 82.5 m in from the north-east edge; vegetables. Layout §3.0 |
| Rest of the land | About 4.2 acres north-east of the line, farmed by a tenant; no drip there |
| Climate | 1,155 mm rain, 84 % June–September; 9 dry months; May peak about 7 mm/day evaporation; 20 days a year above 40 °C |
| Pump 1 | 7.5 hp 3-phase submersible, set at 160–180 ft. Drives the drip |
| Pump 2 | 2 hp submersible, set at 260 ft, 3–4 m³/h estimated. House, garden and tank; never the drip |
| Water level | Static level stands just below ground level, so lift is small and most pump head appears as pressure |
| Pump room | 10 m south of the house, 9 × 11 ft outside, 10-inch walls. Both pump starters live here |
| House G+1 | HA server, meter box, internet, router, 16-port PoE switch |

## 3. Hydraulics (Jain Irrigation, under subsidy)

### 3.0 Plot and zone layout (agreed 2026-12-14)

Drawing: `docs/land-layout.svg`. Boundary measured by the owner on Google
Maps (clockwise from the north corner): north-east edge 212.35 m, south-east
edge 230.61 m (forest side), south-west edge 94.09 m + 45.08 m notch +
102.60 m, north-west edge 146.06 m, north-corner notch 22.67 m + 32.54 m;
about 10.13 acres (the lengths miss closing by about 14 m, so peg corners on
site). Gate on the north-east edge 112.19 m from the north corner.

- **Drip parcel:** fixed 2.40 ha, everything south-west of a straight line
  parallel to the north-east edge, 82.5 m in from it. A tenant farms the
  rest, so the parcel is used in full: nothing squeezed, nothing left over.
- **House and control room:** about 25 × 25 m (610 m²), just north-east of
  the parcel line, south-east of the road, about 80 m in from the gate.
- **Road:** 4 m, straight from the gate past the house to the notch corner,
  about 181 m in, where the south-west edge turns in. It ends there in an
  8 × 8 m hammerhead turning area, widened into Z4, for turning a tractor
  and trolley. Past the corner the boundary leaves under 1 m, so the far 46 m
  of the east zones is reached along their row ends. The first 82.5 m
  crosses the tenant's land (330 m², right of way). Inside the parcel it
  takes 425 m² (about 1.8%); 755 m² in all. The mainline and the zone
  feeders run along it.
- **Zones:** six of 0.3928 ha (0.97 acre) each, the whole parcel except the
  road.
- **Phase 2:** only if the tenant's land later joins the drip. The capped
  manifold stubs, the empty conduit and the spare relay module stay as cheap
  provisions for that.

| Zone | Shape | Position |
|---|---|---|
| Z1 | Two strips of about 97 × 20 m, one either side of the road: Z1a (south-east) and Z1b (north-west), each on its own valve | Along the parcel line, next to the control room |
| Z3, Z5 | Rectangles of about 98–100 × 40 m | North-west of the road |
| Z2, Z4, Z6 | Rectangles of about 97 × 41 m; Z4 has the turning area cut from its road side | South-east of the road |

The road splits the parcel 0.98 ha / 1.38 ha, which is why Z1 takes both
sides.

**Zones and valves (agreed 2026-12-19):** the six zones stay the unit for
tenants, schedules and billing. Each is split into two subzones of about
0.20 ha with their own valve and their own 75 mm pipe from the manifold,
12 valves in all: Z1a/Z1b are Z1's two strips; Z2–Z6 split at the middle
of the zone into a road-side half (a) and a far half (b). Both subzones of
a zone open together, so each pipe carries about 10.9 m³/h (about 0.75 m/s)
instead of 21.8 m³/h. This answers Jain's concern that a 75 mm pipe can't
take a whole zone at 2 LPH. The rejected alternatives were 6 valves on
75 mm (1.5 m/s, about 0.45 bar lost to the farthest zone) and 6 valves on
90 mm.

**Rows and pipes (Jain's layout method):** rows run NE–SW, parallel to the
road, at 1.2 m; laterals about 41 m, all one way from a submain on the zone
edge. Submains run perpendicular to the road, two zones per trench where
they meet, so the field has four trenches, the fewest this layout allows:

| Trench | Pipes | Note |
|---|---|---|
| Z1a / Z2 edge (south-east) | Z1a, Z2a, Z2b | Z2a stops at the middle of Z2 |
| Z4 / Z6 edge (south-east) | Z4a, Z4b, Z6a, Z6b | 4 pipes on the road half, 2 beyond |
| Z1b / Z3 edge (north-west) | Z1b, Z3a, Z3b | |
| Z3 / Z5 edge (north-west) | Z5a, Z5b | |

Feeders run beside the road; 5 pipes (Z1b, Z3a, Z3b, Z5a, Z5b) cross it
once near the control room at 6 kg/cm², 0.9–1.2 m deep. In each trench the
pipes lie in a fixed order (each zone's pipes on its own side, the a pipe
outside), colour-taped every 10 m and drawn as a cross-section, so a drip
line is never tapped into the wrong pipe. Headlands of 4–5 m at the parcel
line and the far boundary.

### 3.1 Layout

| Parameter | Value | Note |
|---|---|---|
| Crop spacing | 1.2 m rows × 0.30 m drippers | Chosen for the maximum subsidy |
| Laterals | 16 mm inline, Class II, not pressure-compensating | About 3,270 m per zone, in runs of about 41 m |
| Zones | 6 × 0.393 ha (0.97 acre), each 2 subzones, see §3.0 | 12 valves, each with its own 75 mm pipe from a central manifold in the control room; about 1,700 m of 75 mm |
| Drippers per zone | about 10,900 | 0.393 ha at 1.2 × 0.30 m |
| Dripper flow | **2 LPH** (Jain's drawing, assumed 2026-12-19) | 5.56 mm/h |
| Zones running at once | **2** (4 valves), plus fertigation | The controller's limit is an admin setting (default 1). A third zone would need about 65 m³/h, beyond the pump |

At 2 LPH: a subzone takes about 10.9 m³/h, a zone 21.8 m³/h, two zones
43.6 m³/h. Jain's engineer quotes 40–50 m³/h for the 7.5 hp; §3.3 must
confirm it at drip pressure, not open discharge. Rounds: Z1 + Z6, Z2 + Z5,
Z3 + Z4. Running fewer zones at once never hurts the crop: the same daily
volume takes longer, which only matters when 3-phase supply hours are short.

**Sizing:** the 110 mm main (pumps to manifold, no 90 mm section), the
hydrocyclone, disc filter, water meter and relief valve are sized for
44–50 m³/h; otherwise filters pass sand or the meter runs out of range.
Each 75 mm pipe carries only one subzone.

### 3.2 Head unit (in the pump-room extension)

Order from the pump: non-return valve per pump, pressure-relief valve,
hydrocyclone, pressure port P1, venturi injector branch, disc filter,
pressure port P2, pulse water meter, manifold with 12 zone valves and capped
stubs for phase 2.

- **Hydrocyclone:** one, sized for 44–50 m³/h (two zones at 2 LPH), with
  a sand chamber that drains to the extension floor. A hydrocyclone only
  separates sand inside its rated flow band, so Jain sizes it once §3.3 and
  the zones-at-once limit are known.
- **Filter:** 120-mesh disc filter rated for 50 m³/h. The injector joins before it.
- **Pressure relief:** set below the 4 kg/cm² rating of the 75 mm PVC
  (about 3.5 bar, Jain to confirm). The deep submersible can exceed the
  pipe rating against a closed valve.
- **Zone valves (owner supplies, Jain plumbs in):** 12 × solenoid, 24 V AC,
  normally closed, manual-open screw, flow-control knob, rated 10 bar or
  more. Sized to subzone flow (about 11 m³/h, so 1½" is enough; 2" also
  works), not to the pipe; one size for all 12. Local option: INOVATO 2"
  T-type, BSPT, ₹3,080 + 18 % GST; ask for 1½". Fitted with unions so a
  valve can be removed without cutting pipe, outlets labelled Z1a to Z6b.
  A manual ball valve on each for servicing (Jain); closing one half's ball
  valve also runs the other half alone by hand.
- **Air/vacuum release valve** at the inlet of each submain (12).
- **Flush valve** at the end of each submain (12), including where each a
  submain stops at the middle of its zone.
- **Venturi suction line:** ball valve and non-return valve (Jain), and the
  fertigation solenoid (24 V AC, NC, ¾–1", owner supplies) worked by the
  controller.
- **Owner-supplied parts Jain plumbs in:** the 13 solenoids, both pressure
  transmitters (each behind an isolation ball valve and a snubber on a G1/4
  port), and the pulse water meter. Jain fits them with no electrical
  connection; the owner's electrician wires everything (§11).
- **Phase 2:** 4 capped manifold stubs.

### 3.3 Pump test (2026-12-13)

Method: run each pump 10–15 min first, then time 3–5 min into the
rectangular tank. Flow (m³/h) = length × width × rise (m) × 60 ÷ minutes.
Note the starter's ammeter reading and voltage. If possible, repeat with a
gauge and gate valve throttled to 2.5 kg/cm²; that figure is the design
flow.

| Measurement | 7.5 hp | 2 hp |
|---|---|---|
| Static water level | TBD | TBD |
| Level after 10–15 min | TBD | TBD |
| Open-discharge flow | TBD | TBD |
| Flow at 2.5 kg/cm² | TBD | TBD |
| Current, voltage | TBD | TBD |
| Sand or cloudy at start | TBD | TBD |

### 3.4 Jain bill

The 2026-12-06 estimate (₹4.34 lakh with GST, farmer share ₹1.68 lakh at
80 %) still showed 9 zones and no solenoids. The additions in §3.2 have
been sent to Jain. Pending a revised bill:

- 12 zone valves (6 zones × 2 subzones, §3.0), with 12 ball, flush and air
  valves, about 1,700 m of 75 mm, and a trench cross-section with the pipe
  order. Hydraulic check at 2 LPH: discharge variation within 10 % per
  subzone and the pump curve at about 44 m³/h.
- One hydrocyclone and a disc filter for 44–50 m³/h instead of 2 × 50 m³/h
  hydrocyclones and screens; 110 mm instead of the 6 m of 90 mm.
- Non-return valves, relief valve, per-zone air/vacuum valves, pressure
  ports, a meter slot, union-ended solenoid positions on the manifold,
  phase 2 stubs.
- Dripper flow stated (2 LPH).
- The ₹2,798 gap between "Total (A+B+C+D)" and "Total cost with G.S.T.".

Jain supplies only non-electrical parts. They will plumb in the owner's
solenoids, transmitters and water meter but not wire them; Jain's own smart
controller and electrician are not used. Agree with Jain before ordering:
the solenoid size and connection (thread type, BSP, union ends), the meter
size and connection, and the port size for the transmitters.

## 4. Power

- **Grid 3-phase only** for the 7.5 hp. Power cuts are frequent, so the
  controller fits irrigation into whatever supply arrives (§6.3).
- **Control panel on the house inverter** (about 30–50 W): controller,
  power supplies, phase-relay monitoring, THR320D. The motors stay on grid.
  The controller stays online through a cut and reports grid loss.
- **2 hp pump** may run on a diesel generator for the house during cuts. It
  can't pressurise a drip zone (3–4 m³/h ≈ 0.3 LPH per dripper), so it
  never feeds the drip. The two pumps never run at once.
- **Solar later (not now):** keep room for about 7–10 kWp near the pump
  room, wall space for a solar pump controller (VFD), a spare conduit to the
  array spot, and a changeover-ready starter panel. A solar VFD can usually
  drive the existing motor. Check the PM-KUSUM subsidy when the time comes.

## 5. Controller

### 5.1 Hardware

| Part | Role |
|---|---|
| Waveshare ESP32-S3-ETH-8DI-8RO (about €50, bought in the EU) | The controller. ESPHome, Ethernet, 8 relays (10 A, 250 V AC), 8 isolated inputs, RS485, 7–36 V DC. The PoE variant works too but isn't needed |
| Waveshare Modbus RTU Analog Input 8CH (€25–40, bought in the EU) | Reads 4–20 mA sensors on RS485, 7–36 V DC |
| Phase 2: Waveshare Modbus RTU Relay 8CH or 16CH | Extra zones and the flush valve on the same RS485 line |

Not to be confused with the Waveshare "Modbus POE ETH Relay (B)", which has
fixed firmware and can't hold the safety rules.

### 5.2 I/O map

| Terminal | Connected to |
|---|---|
| R1 | 7.5 hp start: coil of a 24 V DC interposing relay whose contact sits in the starter's AUTO path |
| R2–R7 | Zone 1–6: each relay drives both subzone solenoids (a and b) of its zone |
| R8 | Fertigation solenoid (24 V AC) |
| DI1 | Water meter pulse (reed contact) |
| DI2 | 3-phase OK: phase-failure relay auxiliary contact |
| DI3 | Selector switch in AUTO: auxiliary contact on the MANUAL–OFF–AUTO selector |
| DI4 | Pump running: auxiliary contact on the pump contactor |
| DI5 | Overload or E-STOP tripped: auxiliary contacts |
| DI6 | Fertiliser-tank low float (optional) |
| DI7–DI8 | Spare |
| RS485 | Analog module (AI1 = P1 before filter, AI2 = P2 after filter, AI3–AI8 spare); phase 2 relay module |

Spare relays: none in phase 1. The a and b solenoids of a zone land on
separate terminals in the panel, joined by a link to their relay, so b can
later move to the relay module (§5.4) without rewiring the field. The
phase 2 relay module adds 8–16.

### 5.3 Integration

- ESPHome device name `irrigation`: `esphome/irrigation.yaml` (farm) and
  `esphome/irrigation-bench.yaml` (bench, pressure checks off). The §6 rules
  are in `esphome/irrigation_logic.h`, tested on the Mac by
  `tests/test_irrigation_logic.py`. Built with the ESPHome command-line tool
  before the trip; at the farm, HA's ESPHome integration adopts it over the
  LAN.
- The relays are internal to the firmware. HA never switches the pump or a
  valve directly; it calls board actions `run_zone(zone, litres)`,
  `stop_all`, and `dose(zone, kg, max_s)`.
- Entities exposed (indicative): P1/P2 pressure (bar), flow (m³/h), total
  water (m³), grid OK, AUTO selected, pump running, active zone, per-zone
  valve state, fault text, and "HA last seen".
- ESPHome's built-in web page on the LAN lets a phone on farm Wi-Fi run or
  stop a zone with HA down.

### 5.4 Subzone control (later, optional)

Phase 1 drives each zone's two solenoids from one relay, so the firmware
keeps 6 zones and needs no change. Separate control of the a and b halves
comes in three steps, each usable on its own:

1. **By hand, now:** close one half's ball valve at the manifold and run the
   zone; the other half runs alone. For repairs and checks, not schedules.
2. **Hardware:** add the Waveshare Modbus RTU Relay 8CH on the existing
   RS485 line (address 2, input-to-relay linkage off). Move each b wire from
   its link to the module: board R2–R7 then drive the a valves, module
   relays 1–6 the b valves, module relays 7–8 stay spare. 24 V AC through
   its contacts like the board's.
3. **Firmware:** a valve map (zone → its a and b outputs) and a per-run
   choice of a, b or both, default both; schedules, tenant zones and
   billing stay per zone. Per-subzone flow baselines (about half a zone's)
   for the start, no-flow and burst checks. A run may hold up to 4 valves,
   the same flow as 2 whole zones.

Safety with valves on the module: if RS485 replies stop for 10 s the board
stops the pump (the analog module shares the line, so §6.1's RS485 rule
already covers it). A b valve then held open by the module passes no water,
because the pump is on the board's own R1. Uses once it is in: watering
one half more (a wetter or sandier strip), finding a leak by running each
half alone, and letting a tenant crop the two halves differently.

## 6. Rules on the controller

These run on the board whatever HA is doing. Defaults are commissioning
starting points, adjusted after the first weeks of data.

### 6.1 Safety

| Rule | Default |
|---|---|
| Pump may start only with a zone valve open, 3-phase OK and AUTO selected | always |
| Order | Open the run's zone relays one at a time, 1 s apart (each switches its zone's two solenoids; spreads the switch-on surge on the transformer), wait 3 s, start pump; stop pump, wait 5 s, close the valves |
| Start check | 30 s after start: flow ≥ 50 % of the zone's baseline and pressure normal, else all off + fault |
| No flow while running | flow ≈ 0 for 20 s: all off + fault |
| Burst | flow > 130 % of baseline and P2 < 70 % of baseline for 30 s: all off + fault |
| Overpressure | P2 > 3.2 bar for 5 s: all off + fault (relief valve about 3.5 bar) |
| Pump running without command, or commanded but not running | DI4 disagrees with R1 for 10 s: all off + fault |
| Sensor fault | any 4–20 mA loop < 3.5 mA or > 20.5 mA: all off + fault |
| RS485 lost | no reply from the analog module for 10 s: all off + fault |
| Grid lost | DI2 drops: R1 off at once, valves close after 5 s, the zone's progress is kept |
| Zones at once | Admin setting 1–3, default 1; set to 2 at 2 LPH once §3.3 confirms the flow. Start-check, no-flow and burst baselines are kept per zone combination |
| Faults latch | until cleared from HA or the board's web page |

### 6.2 Fertigation cap

R8 opens only while its zone is running with normal flow. It closes on HA's
weight-based stop, or at the time cap (1.5 × the expected dose time),
whichever comes first, and whenever zone flow stops.

### 6.3 Guarded auto-resume

After a cut, a run resumes on its own only when all of these hold:

- 3-phase has been OK for 3 min (adjustable 2–5).
- Only the volume still owed for today is run.
- The start check in §6.1 passes.
- The time is inside the allowed window (default all day, adjustable).
- Auto-run is not blocked by the dashboard switch.

Every start is announced on phones.

### 6.4 Fallback schedule

If HA has been unseen for 24 h, each zone runs once a day for a fixed
seasonal volume stored on the board (set from HA while it is up), inside
the allowed window, with every rule above. HA takes over when it returns.

## 7. Home Assistant's part

- **Schedules and water owed:** a daily target volume per zone from season
  and weather, a rain skip, and carry-over of volume missed during cuts.
- **Soil feedback (decided 2026-12-13):** the indicator zone's moisture
  trend (§8), S2108 spot checks and the weather forecast adjust each zone's
  daily water **automatically**, within a cap of the seasonal volume set by
  `input_number.irrigation_auto_adjust_pct` (default ±20 %, admin-only, on
  the System view). HA sends a daily summary of every adjustment.
  Fertiliser and EC findings (rising EC, leaching runs, dose changes) are
  **suggestions only**: notifications the owner approves; HA never changes
  a dose on its own.
- **Fertigation programs:** dose per zone in kg; stop by weight (§9).
- **History:** per-zone flow and pressure baseline; slow-clog and
  filter-ΔP trends; alert when the gap across the filter (P1 − P2) exceeds
  0.5 bar.
- **Notifications:** every start, finish, fault, and "probe disturbed".
- **Status screen:** a wall tablet in the house control room shows the
  Irrigation view in kiosk mode; the M5Stack Tough is the pump-room screen.
- **Dashboard:** an Irrigation view with zones, live P1/P2/flow, the active
  run, today's volumes, the dose tank weight, faults, the auto-run block
  switch and the allowed window.
- **Remote access** through Tailscale, as for the rest of the farm. The
  caretaker can see status, run a zone by hand and stop everything, but not
  change schedules, doses or safety settings (security spec §3).

Package `config/packages/irrigation.yaml` (tested by
`tests/test_irrigation_package.py` against the controller's entity names):

- Daily target per zone = May-peak litres (one helper per zone) × season
  factor (monthly evaporation from the land report, May = 1.0) × (1 + soil
  adjustment). At the start time it asks the controller for the target
  minus any water still owed, so a missed day is never doubled; a rain
  forecast at or above the skip threshold skips the day.
- Soil feedback at 21:00: ±5 % a day toward the moisture band, inside the
  owner's cap. Fallback litres on the controller set nightly to 80 % of the
  average zone target.
- Scripts: run a zone, fertigate a zone (run, clean water first, then dose),
  stop all, clear fault (owner only, never automatic).
- Notifications: every controller event (faults as critical), refused
  commands, filter gap above 0.5 bar for 10 min, probe disturbed, and a
  20:30 summary.

First-time settings after installing (helpers start at their minimum):
start time (e.g. 05:30), schedule on, May-peak litres per zone, cap 20 %,
moisture band (from the first weeks of MS01 readings), rain skip 10 mm,
clean water before a dose 10 min, the weather entity (Met.no's default is
`weather.forecast_home`) and the MS01 moisture entity.

## 8. Sensing

| Sensor | Where | How |
|---|---|---|
| 2 × 4–20 mA pressure transmitter, 0–10 bar, G1/4 (Pro-Range PR15C-PA-010 class, about ₹2,000) | P2 required; P1 recommended (adds the automatic filter-ΔP alert; without it, read Jain's manual gauges). Each with an isolation valve and a snubber | Analog module AI1/AI2; 24 V loop. Check the transmitter's minimum supply voltage on its datasheet |
| Pulse water meter, sized to the largest allowed flow (up to about 35 m³/h for 3 zones) | After the disc filter | DI1 |
| Phase-failure relay | Pump starter panel | Contact in series with the coil; auxiliary contact to DI2 |
| MS01 + THR320D | Indicator zone: the drip zone nearest the control room, about 6 m | THR320D inside the control room; probe 15–20 cm deep, 10 cm from a dripper, a few rows in from the edge and clear of the roof's drip line; the plug joint kept indoors or sealed. Into HA via SonoffLAN (HACS) |
| SenseCAP S2108 (moisture, temperature, EC) | Portable: weekly spot checks in the other zones, kept indoors | LoRaWAN through the SenseCAP M2 gateway, both set to **IN865**; the gateway's built-in ChirpStack (Local Network Server) publishes over MQTT to Mosquitto on HA, so readings work without internet. An `input_select.s2108_zone` (set by whoever moves it) tags each reading with its zone; HA ignores readings for the first few hours after a move. Uplink 5–10 min while deployed. Bench-test the IN865 setting and the MQTT path in the Netherlands |
| Handheld EC/TDS pen | Borewell water | Test now, as the land report asks |

A probe reading suddenly near-zero moisture, or air-like temperature swings,
means it was pulled out; HA notifies.

## 9. Fertigation

- **Soluble fertilisers only** through the venturi, injected before the disc
  filter. Organic brews (JLF, JMS, jeevamrut) are applied by hand.
- **Dose by weight:** a 100–150 L stock tank stands on the M5Stack Scale Kit
  (4 load cells, up to 200 kg) under a stiff plate, with slack hoses. Tare
  before each dose; dose = weight before − weight after. HA closes R8 at
  the target and before the tank runs dry.
- **Sequence in each zone run:** clean water first, then the dose, then
  10–15 min of clean water.
- **M5Stack Tough (bought):** local pump-room screen on ESPHome showing the
  active zone, P1/P2, flow, tank weight and faults, fed directly by the
  irrigation board over the LAN (ESPHome packet transport) so it keeps
  working when HA is down. Needs Wi-Fi in the pump room (an access point on
  the spare Cat6). The scale's Weight unit goes on the irrigation board if
  two header pins are free (dosing then needs no Wi-Fi), otherwise on the
  Tough. No safety logic on the Tough.
- **Tough screen pages (decided 2026-12-13):** Status (home; coloured state
  band, active zones with litres done/owed, flow, P2), Water (P1, P2, filter
  gap with an alert above 0.5 bar, flow, today's total), Zones (all 6:
  valve, litres owed), Fertigation (tank weight, dose progress, tank low,
  Tare), Power & health (3-phase, AUTO, pump running, trip, controller link,
  HA connected, time), a Run page for manual runs, and a full-screen Fault
  page that pops up on any fault. Built in `esphome/irrigation-screen.yaml`;
  backlight dimming waits until the power chip is confirmed on the device. Swipe between pages; back to Status after 60 s idle; backlight dims
  after 5 min, stays bright on a fault.
- **Tough controls:** Stop all (press and hold 2 s), Tare, and run a zone by
  hand (zone and litres). Runs started there pass through every board rule
  like any other. **Faults cannot be cleared from the Tough:** that needs
  the phone app, after reading the details and fixing the cause.
- **Manual run on the Tough:** pick a zone (1–6), then a litres preset
  (500 / 1,000 / 2,000 / 5,000 L), then confirm ("Run zone 3, 2,000 L?").
  Shows "≈ N min" once the zone's expected flow is set. Each confirmed run
  is queued on the board, which groups zones up to its zones-at-once limit.
- **Tough language:** English (the caretaker reads English and Hindi; English
  fits the 2" screen best and needs no extra font).

## 10. Pump room

- **Electrical room** (plastered, about 2.2 × 2.8 m inside): the DIN panel,
  both starters, the THR320D. Louvred vents high and low; the panel off the
  sun-facing wall; an SNZB-02WD watches its temperature.
- **Extension** (iron mesh, insulated or gapped roof): head unit, manifold,
  fertiliser tank (downwind of the door, never in the electrical room),
  sloped floor and drain for backflush and hydrocyclone purge, 1 m working
  space in front of filters and valves, the Aqara flood sensor on the floor.
- **Security:** a lockable mesh door with an SNZB-04P door sensor.
- **Penetrations:** every cable through the dividing wall in a sleeve,
  sealed, with a drip loop on the wet side.
- **Earthing and surge:** the pump room's own earth pit; surge protection on
  both pump feeds and on the control panel.

### 10.1 Control panel

Two boxes. The **230 V box** (Noark PHS 36T, fitted by the electrician with
parts bought in India): RCBO, surge protector, phase-failure relay, the two
BASIC-ZB1GSP kill switches, L/N/PE out. The **controller panel** (Noark PHS
48T, built and tested in the Netherlands): everything else below, with L/N/PE
input terminals, so on site the electrician only lands wires on terminals.
Rows: PSU, transformer, fuse, analog module; controller and Finders; relay
module (D) and the 230 V input; field terminals above the glands.

230 V (from the inverter circuit) → RCBO/MCB → surge protector → 24 V DC
PSU (Mean Well HDR-60-24 class) for the controller, the analog module and
both sensor loops. A separate 24 V AC transformer, 40 VA (Hager ST314 class), feeds the solenoids: up to 2 zones (4 solenoids) plus the fertigation valve held open, with switch-on staggered per zone. Coil budget: the worst moment is 3 coils held while one zone's 2 coils switch on; all 5 held is the steady load. INOVATO 24 V AC coils are quoted at about 3 VA held and up to 6 VA at switch-on (2-way coil: 0.125 A held, 0.25 A inrush; figures from a seller summary, not a datasheet), so about 21 VA worst case and 15 VA steady, about half of 40 VA. Read the label on the coils bought and measure one with a clamp meter at commissioning; a 60 VA transformer is needed only if a coil draws more than about 6 VA held or 10 VA at switch-on. DIN
terminals, ferrules on every stranded end, IP65 glands, labelled wires.
Shielded sensor cables earthed at the panel end only.

## 11. Cables and conduits

### 11.1 Cables

| Link | Cable |
|---|---|
| Panel → manifold junction box | 16-core 1.0–1.5 mm² copper (1 common + 12 zone valves + fertigation + spares) in PVC conduit, so each subzone has its own core; gel-filled connectors at each valve |
| Transmitters → analog module | 2-core shielded instrument cable, 0.5–0.75 mm² |
| Water meter → DI1 | 2-core shielded, 0.5 mm² |
| Controller ↔ analog module | Short twisted pair inside the panel |
| R1 → interposing relay; auxiliary contacts → DIs | 0.75–1.0 mm² control wire |
| Mains to the panel | 3-core 2.5 mm² from the inverter circuit |
| Pump room → house | 2 × outdoor gel-filled Cat6 (one spare) |

### 11.2 Conduits during drip trenching (about mid-January 2027)

Rules: power and low voltage in separate conduits, 300 mm or more apart;
beside the water pipe, never above it; power 0.6–0.75 m deep with warning
tape 200–300 mm above; HDPE double-wall or rigid PVC 32–50 mm with long
bends; a pull rope in every conduit; a draw pit every 30–50 m and at every
turn; one spare conduit per route; ends sealed; every run photographed and
measured from fixed points before backfilling.

| Route | Contents |
|---|---|
| House ↔ pump room | 2 × Cat6 in one conduit; inverter power in another |
| Pump room → MS01 zone | MS01 cable in a small conduit |
| Pump room → phase 2 area | Empty |
| Pump room → future solar spot | Empty |
| House → main gate | Empty (or Cat6 now) |
| Along drip trenches → near each corner | Empty, for floodlights, cameras or a LoRaWAN relay later |

Far-corner floodlights are standalone solar units with motion sensors for
now; the conduits keep cabling them later open.

## 12. Parts and sourcing

Buy in the EU and bench-test before the trip: the controller, the analog
module, a 4–20 mA signal generator, and optionally the 24 V panel parts so
the low-voltage side arrives pre-built (`docs/india-trip-plan.md`). Buy in
India: transmitters, water meter, transformer, phase-failure relay, mains
panel parts, cables, conduits, the 13 solenoid valves. Jain supplies the
other drip parts and plumbs in the owner's solenoids, transmitters and meter.
Already owned and carried from the Netherlands: MS01 × 4, RL560 × 4,
THR320D × 3, S2108, SenseCAP LoRaWAN starter kit (EU868 hardware; set to
IN865), M5Stack Tough, M5Stack Scale Kit. The DFRobot SEN0257 is not used.
Quantities: `docs/shopping-list.md`.

## 13. Open items

- Pump-test results → flow at drip pressure (two zones need about
  44 m³/h), design flow, zone baselines (§3.3).
- Jain's 12-valve drawing and hydraulic check (§3.4).
- Confirm the solenoid coil's VA on the label or with a clamp meter (§10.1; quoted figures fit 40 VA), and 1½" or 2" valves.
- Jain's revised bill, checked line by line (§3.4).
- Relief-valve and overpressure set points with Jain.
- Confirm the SenseCAP M2 gateway accepts the IN865 plan.
- Confirm the pressure transmitters run on a 24 V loop with the analog
  module's input burden.
- Seasonal fallback volumes, set after the first weeks of data.

## 14. Verification

Run with the electrician and Jain present:

1. **MANUAL:** the starter runs the 7.5 hp with the controller unpowered; a
   solenoid's manual-open screw waters its zone.
2. **AUTO run:** `run_zone(1, 2000)` opens zone 1 (Z1a and Z1b), starts the
   pump after 3 s, stops at about 2,000 L on the meter, then closes the
   valves after 5 s.
2a. **Subzone check:** during a run of each zone, close its a ball valve,
   then its b ball valve: each time the flow drops to about half and the
   right half of the field stops dripping. This proves every drip line is
   tapped into its own subzone's pipe.
3. **No-flow trip:** close zone 1's ball valve during a run: pump off within
   about 20 s, fault latched, phone notified.
4. **Overpressure:** throttle downstream until P2 passes the trip point:
   pump off within 5 s; the relief valve opens before the pipe rating.
5. **Phase loss:** remove one phase fuse during a run: the phase relay drops
   the coil at once, DI2 drops, valve closes, fault and notification.
6. **Auto-resume:** cut the grid during a run, restore it: nothing for 3 min,
   then the owed volume runs and a start notice arrives.
7. **Sensor fault:** disconnect P2's loop: all off, fault names the sensor.
8. **HA down:** stop HA mid-run: the run finishes and stops cleanly; with HA
   off for 24 h, the fallback runs.
9. **Dose:** `dose(1, 2, 600)` closes R8 at about 2 kg lost from the tank; pull
   the scale's Wi-Fi mid-dose and R8 still closes at the time cap.
10. **Kill switch:** turn `switch.pump` (BASIC-ZB1GSP) off during a run: the
    motor stops even though R1 is closed.
