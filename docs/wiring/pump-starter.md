# Pump starter integration — for the electrician

Two submersibles in the pump room, each with its own DOL starter
(contactor K1, overload relay OL, START and STOP push buttons, hold-in
contact K1-aux).

- **7.5 hp (3-phase), drip irrigation.** Started by the pump-room
  irrigation controller (Waveshare ESP32-S3-ETH-8DI-8RO, ESPHome name
  `irrigation`) through an interposing relay. The SONOFF BASIC-ZB1GSP `pump`
  sits in series as a remote kill switch. Design:
  `docs/superpowers/specs/2026-12-12-drip-irrigation-design.md` §5–6.
- **2 hp, house and tank.** Started by the BASIC-ZB1GSP `pump_2hp`.

Extra parts per starter: a 3-position selector MANUAL–OFF–AUTO (S-AM) with a
spare auxiliary contact block, a latching mushroom-head emergency stop
(E-STOP), and a spare auxiliary contact on K1 and on OL. The 7.5 hp also
gets a phase-failure relay (PFR: phase loss, phase sequence, under-voltage)
with two contacts, and an interposing relay KR with a **24 V DC coil**.

## Control voltage — read first

The BASIC-ZB1GSP is a 250 V AC device. The circuit it switches **must be
230 V line-to-neutral**. If a starter coil is 415 V line-to-line, add an
interposing 230 V relay: the Sonoff drives that relay's coil, and its
contact replaces the Sonoff contact below. Never connect 415 V across the
Sonoff. The irrigation controller only ever switches KR's 24 V DC coil; no
230 V or 415 V reaches its terminals.

## 7.5 hp control circuit

```
 Control L ─► PFR (NO, closed when 3-phase OK) ─► E-STOP (NC) ─► OL (NC) ─► STOP (NC) ─┬─► S-AM:MANUAL ─► START (NO) ─┬─► K1 coil ─► N
                                                                                        │                 └─ K1-aux ────┘
                                                                                        ├─► S-AM:OFF    (open)
                                                                                        └─► S-AM:AUTO   ─► `pump` BASIC contact (NO) ─► KR contact (NO) ─► K1 coil ─► N

 24 V DC panel supply + ─► irrigation R1 ─► KR coil ─► 24 V DC 0 V
```

- **MANUAL:** the original START/STOP/hold-in circuit, unchanged. Neither
  the controller nor Zigbee has any effect. The PFR still protects it.
- **OFF:** the coil cannot be energised from either path. This is the local
  stop for AUTO.
- **AUTO:** the motor runs only while **both** the `pump` BASIC contact
  (permit) and KR (the controller's start) are closed. `pump` off from a
  phone always stops the motor; `pump` on only permits.
- **PFR, E-STOP and OL** are in series with both paths. Any of them drops
  the coil regardless of mode, controller or Zigbee state. The E-STOP stays
  latched until twisted to release.
- **No no-volt release in AUTO.** The AUTO path bypasses the hold-in
  contact. Restart after a cut is decided by the controller's guarded
  auto-resume (3-phase stable for 3 min first), not by the circuit. The
  `pump` BASIC uses `power_on_behavior: previous`.
- The BASIC-ZB1GSP and KR switch only the coil circuit (< 1 A). Never put
  either in the motor power path.
- BASIC-ZB1GSP power: L and N from the 230 V control supply.

### Feedback to the irrigation controller (24 V DC side)

Use **separate** auxiliary contacts for these. Never share one contact
between a 230 V circuit and a 24 V input.

| Controller input | Contact |
|---|---|
| DI2 3-phase OK | PFR second contact (closed when OK) |
| DI3 AUTO selected | S-AM auxiliary block, AUTO position |
| DI4 pump running | K1 auxiliary NO |
| DI5 tripped | OL auxiliary (closes on trip) in parallel with an E-STOP auxiliary NO |

Wire each input as the Waveshare wiki shows for dry contacts, with
0.75 mm² control wire and ferrules.

### Energy meter (optional)

If a Zigbee 3-phase CT meter is fitted for energy figures: three CT clamps
on L1, L2, L3 of the motor feed after the contactor, voltage taps per its
manual, power from the control supply. Protection no longer depends on it.

## 2 hp control circuit

```
 Control L ─► E-STOP (NC) ─► OL (NC) ─► STOP (NC) ─┬─► S-AM:MANUAL ─► START (NO) ─┬─► K1 coil ─► N
                                                   │                 └─ K1-aux ────┘
                                                   ├─► S-AM:OFF    (open)
                                                   └─► S-AM:AUTO   ─► `pump_2hp` BASIC contact (NO) ─► K1 coil ─► N
```

- Same meaning of MANUAL, OFF and AUTO as above.
- `pump_2hp` uses `power_on_behavior: off`: after a grid or generator
  return the relay comes back open, and only a deliberate HA command closes
  it.
- Its energy metering gives running and dry-run detection
  (security spec §6.2). If the 2 hp is 3-phase, give it a PFR too; if it is
  single-phase, an under/over-voltage relay in the same position.
- The two pumps never run at once.

## Acceptance test (electrician present)

7.5 hp:

1. S-AM = MANUAL, controller and Zigbee unpowered: START runs the motor,
   STOP stops it and it stays stopped.
2. S-AM = AUTO, `switch.pump` on: a zone run from the controller starts the
   motor 3 s after its valve opens; DI4 shows running.
3. S-AM = AUTO, motor running: `switch.pump` off → motor stops although R1
   is still closed.
4. S-AM = AUTO, motor running: turn S-AM to OFF → motor stops; DI3 drops
   and the controller closes R1 and latches a fault.
5. S-AM = AUTO, motor running: press E-STOP → motor stops and stays
   stopped; DI5 shows tripped.
6. Remove one phase fuse while running: PFR drops the coil at once in AUTO
   and in MANUAL; DI2 drops.
7. Cut the control supply for 10 s and restore: the motor must not restart
   until the controller's 3-minute stable-power wait has passed.
8. Overload test per the starter manual: a trip stops the motor in both
   modes.

2 hp:

1. S-AM = MANUAL: START/STOP work unchanged; Zigbee has no effect.
2. S-AM = AUTO: `switch.pump_2hp` on runs the motor; off stops it.
3. S-AM = AUTO, running: cut the control supply 10 s and restore → the
   motor must NOT restart.
4. E-STOP and overload stop it in both modes.
