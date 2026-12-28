# India trip plan (February 2027, 15 days)

Goal: arrive with every device flashed, configured and bench-tested, so the
15 days on site are installing and verifying, not building and debugging.

Design sources: `docs/superpowers/specs/2026-12-12-drip-irrigation-design.md`
and `docs/superpowers/specs/2026-10-12-farm-security-ha-design.md`. Parts:
`docs/shopping-list.md`.

The HA PC and the Dongle Max are already at the farm, so Zigbee pairing
happens on site. Everything ESPHome-based can be built and tested in the
Netherlands without HA: the ESPHome CLI on the Mac compiles and flashes,
and each device's own web page plus `scripts/bench.py` (which starts test
runs the way HA would) are enough for bench tests. Windows laptop:
step by step in `docs/windows-bench-guide.md`. The farm's HA
adopts the devices on arrival.

## 1. Before the trip (Netherlands, now → departure)

### 1.1 Urgent: before Jain's trenching (about mid-January)

- [ ] Send `docs/conduit-instructions.md` to Jain and the electrician, with a
      marked-up site sketch. Ask for photos of every open trench before
      backfilling.
- [ ] Ask Jain: dripper flow assumed for "2–3 zones in parallel"; the revised
      bill; relief valve set point; the solenoid size and connection they
      will plumb in (thread, union ends), the water meter size, and the
      transmitter port size. Tell Jain up to 3 zones may run together:
      hydrocyclone, disc filter, meter and manifold must be sized for the
      largest allowed flow, once the pump test shows what that is.
- [ ] Choose and order the 13 solenoids (12 zone + 1 fertigation) and the
      water meter in India, delivered to the farm before Jain plumbs the
      head unit.
- [ ] Send the pump-test numbers so the TBD values in the irrigation spec
      §3.3 can be filled.

### 1.2 Questions for the electrician (by phone, with photos)

- [ ] Coil voltage of both pump starters (230 V or 415 V)?
- [ ] Does the 7.5 hp starter have a single-phasing preventer (SPP), and does
      it have a spare contact?
- [ ] Is the 2 hp pump single-phase or 3-phase?
- [ ] Inverter: make, rating, and does it have a fast "UPS mode"?
- [ ] Is the house wiring ready for in-wall switches and the siren by
      February?
- [ ] Book his days for the on-site schedule (§3), and Jain's commissioning
      day.

### 1.3 Buy in the EU

Shop links and prices: `docs/eu-buying-list.md`.


- [x] Controller, analog module (arrives early January), bench tools, panel
      parts (PSU, Finder relays, WAGO terminals, Noark enclosure), crimper,
      stripper, wire, surge protectors, M5Stack Tough and Scale Kit, S2108
      and LoRaWAN kit: bought (see the list for details).
- [x] Transformer (Vemer TMC 40/24), WAGO 2002-1611 fuse terminal and
      4 × ESKA 522.020 fuses: ordered.
- [x] Cat6 patch cable (1.5 m).
- [ ] Wire marker clips 0–9.

### 1.4 Build and bench-test

- [x] Irrigation controller ESPHome config written (`esphome/`); bench steps
      in `esphome/README.md`.
- [ ] Irrigation controller: flashed over USB-C,
      on the home LAN. Lamps or LEDs on the relays, wires for the inputs, a
      push button for meter pulses, the signal generator for pressure.
- [ ] Run the irrigation spec §14 tests on the bench: valve-before-pump
      order, start check, no-flow, burst, overpressure, sensor fault, RS485
      loss, grid loss and guarded resume, fallback schedule, dose time cap.
- [ ] Pre-build the controller panel in the PHS 48T (PSU, transformer, fuse,
      controller, Finders, analog module, relay module (D), field terminals,
      L/N/PE input terminals) and label every terminal to match the spec's
      I/O map. Carry it as one unit, transformer packed separately.
- [ ] Flash both 4CH Pro R3s (`storage_fans_a`, `storage_fans_b`) with
      ESPHome; test each relay.
- [ ] M5Stack Tough + Scale Kit: assemble under a stiff board, calibrate with
      water bottles (1 L ≈ 1 kg), build the status screen, test tare and
      dose-by-weight.
- [x] HA irrigation package (`config/packages/irrigation.yaml`).
- [x] HA pump package (`config/packages/pump.yaml`).
- [x] Irrigation and Pumps dashboard views, and the admin-only Farm settings
      dashboard; `scripts/validate.sh` green.
- [ ] Choose and buy the wall tablet (8–10", charge limit or smart-plug
      charging).

### 1.5 Pack

- [ ] Controller panel (PHS 48T, pre-built, checked baggage), empty PHS 36T
      for the 230 V box (cabin), analog module, signal generator
- [ ] All Sonoff devices, MS01 × 4, RL560 × 4, THR320D × 3, POWR320D,
      SWV-ZF2E, Aqara flood sensor
- [ ] S2108 and the LoRaWAN kit (set to IN865 before or on arrival)
- [ ] M5Stack Tough and the Scale Kit
- [ ] USB-to-serial adapter, USB-C cable, small screwdriver set, ferrule
      crimper, multimeter, labels, cable ties

## 2. While you're away (January)

- [ ] Jain trenches and lays pipe; the electrician lays conduits per
      `docs/conduit-instructions.md`; photos of every run before backfill.
- [ ] Pump-room extension built (mesh, roof, drain, sloped floor); cable
      sleeves through the dividing wall.
- [ ] Inverter circuits run to the siren location and the pump-room panel
      position.
- [ ] Order the India parts online to the farm address so they are waiting
      (shopping list Tier 1 irrigation items: transmitter(s), water meter,
      phase-failure relay if no SPP, solenoids, 24 V AC transformer unless
      bought in the EU, cables, conduit, roof siren).

## 3. On site (15 days)

| Day | Work | Who |
|---|---|---|
| 1 | Walk the site: conduit photos vs ground, pump room, head unit progress, network (router, PoE switch, Cat6 house ↔ pump room). Check HA and Z2M are healthy; take a backup | You |
| 2 | Repeat the pump test with a gauge and gate valve if not done; set dripper flow and zones-at-once in the spec | You, Jain |
| 3–4 | Both pump starters: selectors, E-STOP, PFR, both BASIC-ZB1GSPs, auxiliary contacts. Run the MANUAL tests in `docs/wiring/pump-starter.md` | Electrician |
| 5–6 | Mount the pre-built panel; mains side, valve cable, sensor cables, meter, Cat6. Adopt `irrigation` in HA's ESPHome add-on | Electrician, you |
| 7 | Commissioning: irrigation spec §14 with water, zone by zone; record each zone's flow and pressure baseline | You, Jain, electrician |
| 8 | House Zigbee: pair in the checklist order; switches as the wiring allows; door, presence, flood, climate sensors | You, electrician |
| 9 | Sirens wired; alarm package tests (security spec §10) | You, electrician |
| 10 | Fertigation: tank on the scale, recalibrate with a weighed bucket, dose test. MS01 in the indicator zone; S2108 + gateway on IN865 | You |
| 11 | Wall tablet dashboard; caretaker HA user, alarm code, Tailscale share, phone notifications; storage fans and buttons | You |
| 12 | Train the caretaker: dashboard, manual fallback (selector to MANUAL, solenoid manual-open screws), weekly S2108 check | You, caretaker |
| 13–14 | Let it run unattended for 48 h while you watch remotely from the house; fix what shows up | You |
| 15 | Final backup, update `inventory/devices.yaml` (paired), commit exports, leave | You |

Buffer: days 13–14 absorb slips. If wiring isn't ready for in-wall
switches, the house Zigbee work moves to a later trip; irrigation and pumps
come first.

## 4. After you leave

- Remote: Tailscale for HA; notifications on both phones.
- Caretaker: weekly S2108 spot check, filter and flush-valve routine,
  tells you about anything odd.
- You: weekly look at zone baselines and the filter pressure trend; adjust
  seasonal fallback volumes as the weather changes.
