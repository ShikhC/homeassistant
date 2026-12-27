# Shopping list

Quantities derive from `docs/device-inventory.md`; regenerate that first.
Irrigation items follow
`docs/superpowers/specs/2026-12-12-drip-irrigation-design.md`. Prices are
rough estimates (December 2026). Buy the controller, the analog module and
the bench-test tools in the EU so they can be set up before the trip
(`docs/india-trip-plan.md`); buy the other irrigation parts in India. The
EU items with shop links are in `docs/eu-buying-list.md`.

Before buying, check the items marked **Check first**: the existing starters
may already include them.

## Tier 1: must have

Without these, the system doesn't work or the pump and pipes are
unprotected.

| Item | Qty | Rough cost | Needed by | Notes |
|---|---:|---:|---|---|
| Weather hood for PIR-size sensor | 4 | — | Phase 1 | SNZB-03PR2 are indoor units mounted under eaves |
| 5 V USB adapter for Dongle Max | 1 | — | Phase 1 | |
| Main outdoor siren: 220 V electronic hooter or motor siren, audible over several hundred metres | 1 | ₹1,500–5,000 | Phase 2 | Roof, under cover; the small owned siren goes indoors |
| Inverter circuit with MCB to the sirens | 1 | electrician | Phase 2 | |
| MANUAL–OFF–AUTO selector with aux block, E-STOP, aux contacts on K1 and OL | 2 sets | electrician | Phase 3 | One per pump starter; manual fallback and basic safety |
| Waveshare ESP32-S3-ETH-8DI-8RO | 1 | about €50 | Irrigation | ✅ **Bought** (EU) |
| Waveshare Modbus RTU Analog Input 8CH | 1 | €25–40 | Irrigation | ✅ **Bought** (EU), current-mode variant; arrives early January |
| 4–20 mA signal generator | 1 | €15–50 | Bench test | ✅ **Bought** (EU) |
| 3.3 V USB-to-serial adapter | 1 | about €5 | Bench test | ✅ **Bought** (EU), 2 × FT232 |
| 4–20 mA pressure transmitter, 0–10 bar, G1/4 (Pro-Range PR15C-PA-010 class), with **G1/4 brass isolation ball valve + pressure snubber** | 2 (`P1` before filter + `P2` after filter) | ₹2,500 each (+ ₹350 valve/snubber) | Irrigation (buy NOW before head-unit plumbing) | `P2` required for overpressure/burst; `P1` adds automatic filter-clog ΔP alert. Snubbers protect transmitters from pump-start water hammer |
| Pulse-output water meter sized to the head unit | 1 | ₹6,000–15,000 | Irrigation | Reed pulse, e.g. 1 pulse per 10 L. Volume per zone, no-flow, burst and dose checks all depend on it |
| Phase-failure relay (phase loss, sequence, under-voltage), two contacts | 1 | ₹2,000–3,000 | Irrigation | **Check first:** skip if the 7.5 hp starter already has a single-phasing preventer (SPP) with a spare contact. Add one for the 2 hp if it is 3-phase |
| 24 V DC PSU, DIN (Mean Well HDR-60-24 class) | 1 | ₹2,000–3,000 | Irrigation | ✅ **Bought** (EU) |
| 24 V AC zone solenoid valves, normally closed, 1½" or 2" (one size for all; to confirm with Jain), manual-open screw, flow control, ≥ 10 bar (Rain Bird PESB / Hunter ICV class, or a hydraulic valve with a 24 V AC pilot) | 12 (6 zones × 2 subzones) | INOVATO 2" T-type ₹3,080 + 18 % GST locally; ask for 1½" | Irrigation | Jain plumbs them in; agree size and connection with Jain first |
| 24 V AC fertigation solenoid, normally closed, ¾–1" | 1 | ₹3,000–8,000 | Irrigation | On the venturi suction line |
| 24 V AC transformer for the solenoids, 40 VA DIN (Hager ST314 class) | 1 | ₹2,000–4,000 | Irrigation | ✅ **Bought** (EU): Vemer TMC 40/24, with a WAGO 2002-1611 fuse terminal and 4 × T2A fuses |
| RCBO/MCB, mains surge protector, IP65 glands | 1 set | ₹3,000–6,000 | Irrigation | Mains side of the panel. Enclosure, terminals, ferrules and wire already bought in the EU |
| **16-core `1.5 mm²` copper flexible valve cable** (Polycab / Finolex) + IP65 manifold junction box + 13 × IP68 gel-filled valve connectors | 15–20 m (confirm panel→manifold) | ₹4,500–7,000 | Irrigation (order now) | Upgraded from 10-core for **12 independent subzone valves (`Z1a..Z6b`)** + 1 fertigation valve + 1 common 24 V AC + 2 spares (alternative: 2 × 8-core `1.5 mm²`) |
| 2-core shielded instrument cable, `0.5–0.75 mm²` | 25 m | ₹1,200 | Irrigation (order now) | Pressure transmitters (`P1`, `P2`) and reed-pulse water meter |
| **Trench 230 V AC power backbone:** 3-core `2.5 mm²` copper (Polycab/Finolex armored XLPE or heavy-duty FRLS inside conduit) | **250 m** | ₹22,000–32,000 | Drip trenching (order now) | House↔Pump Room inverter feed (`~20 m`) + Road backbone: House→Gate (`72 m`) + House→Z4/Z6 road junction (`116 m`) + slack |
| **Trench 230 V AC branch & 20 ft pole drops:** 3-core `1.5 mm²` copper (inside power conduit) | **500 m** (5 × 100 m coils) | ₹26,000–36,000 | Drip trenching (order now) | 4 drip trench branches (`Z1a/Z2` `95 m`, `Z4/Z6` `95 m`, `Z1b/Z3` `95 m`, `Z3/Z5` `98 m` = `383 m`) + **6 × 20 ft (6.1 m) pole risers + box slack (`+10 m` each = `60 m`)** + 10% buffer |
| **Trench Outdoor Cat6 LAN cable** (100% **Pure Solid Bare Copper 23 AWG**, UV/PE double-jacket gel-filled — **NO CCA!**) | **3 × 305 m boxes (`915 m`)** | ₹27,000–36,000 | Drip trenching (order now) | Home-run from House PoE switch: House↔Pump Room (`2 × 15 m`), Gate (`82 m`), Road End (`114 m`), 4 Trench Ends (`143 m + 222 m + 144 m + 183 m`) incl. **20 ft (6.1 m) pole risers + slack** at all 6 poles. *Note: runs >100 m require either a 250 m PoE-Extend CCTV switch or 1 outdoor PoE switch at mid-road* |
| **Underground Conduits (Power + Signal kept ≥300 mm apart):** HDPE double-wall corrugated (DWC) or heavy-gauge rigid PVC `32–40 mm` | **1,250 m** (~600 m power + ~650 m signal) | ₹35,000–55,000 | Drip trenching (order now) | Covers House↔Pump Room, Gate, Road backbone, all 4 drip trenches, and Pump Room→MS01 (`10 m`). Add extra if pulling spare empty conduits |
| **20 ft Pole Riser Cable Covers:** UV-resistant `25 mm` rigid PVC / GI riser pipe + stainless pole clamps | **80 m** (6 poles × 6.5 m × 2 runs) + **36 clamps** | ₹5,000–9,000 | Trench / pole install | Protects exposed 230 V & Cat6 cables running up all 6 × 20 ft poles (separate power & LAN risers) from sun, birds & damage |
| **Waterproof IP65/IP66 Pole Junction Boxes** (`200×150×100 mm`, UV-stabilized ABS/Polycarbonate w/ gasket) + **30 × IP68 cable glands** (PG11/PG13.5/M20) | **6 boxes + 30 glands** | ₹4,500–7,000 | Trench / pole install | 1 at each of the 4 trench ends + Main Gate + Road Turning Area (for floodlight AC splice, camera PoE coupler & future surge arrestor). Always enter glands from **bottom** with drip loops |
| Underground warning tape ("DANGER ELECTRIC CABLE") + `4–6 mm` nylon pull rope | **600 m tape + 1,300 m rope** | ₹2,500–4,000 | Drip trenching | Tape laid 200–300 mm above buried conduits; pull rope left inside every conduit |
| Masonry / precast draw pits (inspection chambers with removable cover) | **12–14 pits** | local civil | Drip trenching | Every 40–50 m along the road and at every trench T-junction |
| Ethernet surge protector, shielded and earthed | 2 (+ 6 later for poles) | about €15–25 each | Irrigation | ✅ **2 Bought** (EU, Ubiquiti ETH-SP-G2) for House↔Pump Room; add 6 outdoor PoE surge arrestors when installing pole cameras |

## Tier 2: recommended

Cheap insurance or a real convenience. Skip only with a reason.

| Item | Qty | Rough cost | Notes |
|---|---:|---:|---|
| Interposing relay, 24 V DC coil, DIN (Finder 38.51.7.024.0050) | 2 | ₹500 each | ✅ **Bought** (EU). 1 in use, 1 spare |
| Wall tablet, 8–10", with a battery charge limit | 1 | ₹10,000–20,000 | House status screen: zones, weather, controls. Indoors only; HA in kiosk mode |
| Handheld EC/TDS pen | 2 | — | ✅ **Already owned** (owner has 2). Use to test borewell salinity & fertigation stock strength |
| Outdoor IP65 PoE Switch (mid-road box) **OR** 250 m Extend-Mode PoE Switch in house | 1 | ₹3,500–8,000 | **Needed when adding field cameras:** trench-end Cat6 runs are `114–222 m` (past the 100 m standard Ethernet limit) |
| Empty conduits to the corners, gate, phase 2 area and future solar spot | per route | — | Chosen as future-proofing: cheap during trenching, costly to dig later. The place to trim if budget is tight |
| UPS with USB data port, 600–1100 VA (APC BX600C-IN / BX1100C-IN), behind the inverter | 1 | ₹4,000–8,000 | **Check first:** skip if the inverter has a fast "UPS mode" and the PC survives a test cut. Otherwise it rides the changeover and shuts the PC down cleanly when the inverter battery runs flat |

## Tier 3: optional or later

| Item | Qty | Rough cost | When |
|---|---:|---:|---|
| Interposing relay, 230 V coil | 0–2 | ₹500 each | Only if a starter coil turns out to be 415 V |
| Spare coin cells (check each manual: CR2477 / CR2450 / CR2032) | 12 | — | When the first battery dies |
| Standalone solar LED floodlights with motion sensors | 4 | ₹3,000–10,000 each | Any time; far corners, not HA-controlled |
| Zigbee 3-phase CT-clamp energy meter (Tuya PC321-Z-TY class) | 1 | ₹3,000–5,000 | Only for per-phase energy figures |
| Waveshare Modbus RTU Relay 8CH or 16CH | 1 | ₹4,750 (16CH) | Phase 2 drip, only if the tenant's land joins later |
| PoE cameras with on-camera person detection + PoE switch/NVR | 4 + 1 | — | Phase 4; Hikvision AcuSense or TP-Link VIGI, must expose person events to HA |

## Supplied by Jain (in the revised bill)

Non-electrical parts only. Jain also plumbs in the owner's solenoids,
pressure transmitters and water meter, without wiring them.

6 zone ball valves, 6 flush valves, per-zone air/vacuum valves, one
right-sized hydrocyclone, a disc filter, non-return valves on each pump and
on the venturi suction line, a pressure-relief valve, two pressure ports, a
water-meter slot, union-ended solenoid positions, phase 2 manifold stubs.

## Not needed, return if still possible

| Item | Qty | Why |
|---|---:|---|
| SONOFF 4CH Pro R3 | 2 | Two are kept for the storage fans |
| DFRobot SEN0257 (if ordered) | — | Replaced by 4–20 mA transmitters |

## Removed from earlier plans

3 × MINI-ZB2GS (storage fans now on 4CH Pro R3), the 12 V siren PSU, the
KinCony A16S, and the 3-phase meter as a requirement.
