# Shopping list

Quantities derive from `docs/device-inventory.md`; regenerate that first.
Irrigation items follow
`docs/superpowers/specs/2026-12-12-drip-irrigation-design.md`. Prices are
rough Indian market estimates (December 2026). Buy irrigation parts in India.

Before buying, check the items marked **Check first**: the existing starters
and Jain's solenoid package may already include them.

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
| Waveshare ESP32-S3-ETH-8DI-8RO | 1 | ₹5,100 | Irrigation | Robu / Hubtronics. Not the "Modbus POE ETH Relay (B)" |
| Waveshare Modbus RTU Analog Input 8CH | 1 | ₹2,100 | Irrigation | The controller has no analog inputs |
| 4–20 mA pressure transmitter, 0–10 bar, G1/4 (Pro-Range PR15C-PA-010 class), with isolation valve and snubber | 1 | ₹2,500 | Irrigation | After the disc filter (P2): overpressure and burst detection. Check its minimum supply voltage |
| Pulse-output water meter sized to the head unit | 1 | ₹6,000–15,000 | Irrigation | Reed pulse, e.g. 1 pulse per 10 L. Volume per zone, no-flow, burst and dose checks all depend on it |
| Phase-failure relay (phase loss, sequence, under-voltage), two contacts | 1 | ₹2,000–3,000 | Irrigation | **Check first:** skip if the 7.5 hp starter already has a single-phasing preventer (SPP) with a spare contact. Add one for the 2 hp if it is 3-phase |
| 24 V DC PSU, DIN (Mean Well HDR-60-24 class) | 1 | ₹2,000–3,000 | Irrigation | Controller, analog module, sensor loops |
| 24 V AC transformer for the solenoids | 1 | ₹1,000–2,000 | Irrigation | **Check first:** Jain's solenoid package may include one |
| DIN enclosure, RCBO/MCB, surge protector, terminals, ferrules, IP65 glands, labels | 1 set | ₹6,000–10,000 | Irrigation | Control panel |
| 10-core 1.0–1.5 mm² cable, panel → manifold, plus waterproof junction box | 1 run | ₹1,500–3,000 | Irrigation | Gel-filled connectors at each valve |
| 2-core shielded instrument cable, 0.5–0.75 mm² | ~20 m | ₹1,000 | Irrigation | Transmitters and water meter |
| Outdoor gel-filled Cat6 | 2 runs | ₹1,000–2,000 | Irrigation | House ↔ pump room, one spare |
| Conduit for the essential routes: house ↔ pump room (data + power), pump room → MS01 zone | per route | — | Drip trenching | HDPE double-wall or rigid PVC 32–50 mm, pull rope, warning tape (spec §11.2) |

## Tier 2: recommended

Cheap insurance or a real convenience. Skip only with a reason.

| Item | Qty | Rough cost | Notes |
|---|---:|---:|---|
| Second 4–20 mA pressure transmitter, with valve and snubber | 1 | ₹2,500 | Before the filter (P1). Adds the automatic filter-clogging alert; Jain's manual gauges show the same by eye |
| Interposing relay, 24 V DC coil, DIN | 1 | ₹500 | Keeps 230 V out of the controller panel and starter noise off the board. The controller's relays could switch the coil directly |
| Handheld EC/TDS pen | 1 | ₹500–1,500 | Test the borewell water for salt now, as the land report asks |
| Empty conduits to the corners, gate, phase 2 area and future solar spot | per route | — | Chosen as future-proofing: cheap during trenching, costly to dig later. The place to trim if budget is tight |
| UPS with USB data port, 600–1100 VA (APC BX600C-IN / BX1100C-IN), behind the inverter | 1 | ₹4,000–8,000 | **Check first:** skip if the inverter has a fast "UPS mode" and the PC survives a test cut. Otherwise it rides the changeover and shuts the PC down cleanly when the inverter battery runs flat |

## Tier 3: optional or later

| Item | Qty | Rough cost | When |
|---|---:|---:|---|
| Interposing relay, 230 V coil | 0–2 | ₹500 each | Only if a starter coil turns out to be 415 V |
| Spare coin cells (check each manual: CR2477 / CR2450 / CR2032) | 12 | — | When the first battery dies |
| Standalone solar LED floodlights with motion sensors | 4 | ₹3,000–10,000 each | Any time; far corners, not HA-controlled |
| Zigbee 3-phase CT-clamp energy meter (Tuya PC321-Z-TY class) | 1 | ₹3,000–5,000 | Only for per-phase energy figures |
| Waveshare Modbus RTU Relay 8CH or 16CH | 1 | ₹4,750 (16CH) | Phase 2 drip on the southern 4 acres |
| PoE cameras with on-camera person detection + PoE switch/NVR | 4 + 1 | — | Phase 4; Hikvision AcuSense or TP-Link VIGI, must expose person events to HA |

## Supplied by Jain (in the revised bill)

6 × 24 V AC NC solenoid valves with manual-open screw and flow control,
6 zone ball valves, 6 flush valves, per-zone air/vacuum valves, one
right-sized hydrocyclone, a disc filter, non-return valves on each pump and
on the venturi suction line, a pressure-relief valve, two pressure ports, a
water-meter slot, phase 2 manifold stubs. Ask whether a 24 V AC transformer
comes with the solenoids.

## Not needed, return if still possible

| Item | Qty | Why |
|---|---:|---|
| SONOFF 4CH Pro R3 | 2 | Two are kept for the storage fans |
| DFRobot SEN0257 (if ordered) | — | Replaced by 4–20 mA transmitters |

## Removed from earlier plans

3 × MINI-ZB2GS (storage fans now on 4CH Pro R3), the 12 V siren PSU, the
KinCony A16S, and the 3-phase meter as a requirement.
