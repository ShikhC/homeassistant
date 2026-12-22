# ESPHome devices

On Windows, follow `docs/windows-bench-guide.md` instead of the Mac setup
below; it also has the full bench test.

| File | Device |
|---|---|
| `irrigation.yaml` | Pump-room controller (Waveshare ESP32-S3-ETH-8DI-8RO). Farm build |
| `irrigation-bench.yaml` | Same, with pressure checks off, for the bench before the analog module arrives. Never the farm build |
| `irrigation_screen_link.yaml` | Controller side of the encrypted LAN link to the screen (package of `irrigation.yaml`) |
| `irrigation-screen.yaml` | Pump-room screen (M5Stack Tough): pages, controls, the tank scale |
| `irrigation_logic.h` | Run and safety rules, fault codes, screen command format. Plain C++, tested on the Mac by `tests/test_irrigation_logic.py` |
| `tests/logic_test.cpp` | Those tests |

## Setup on the Mac

```bash
python3 -m venv ~/.venvs/esphome && ~/.venvs/esphome/bin/pip install esphome
cp esphome/secrets.yaml.example esphome/secrets.yaml   # then fill it in
openssl rand -base64 32                                # paste as irrigation_api_key
```

Commands run from `esphome/`:

```bash
~/.venvs/esphome/bin/esphome config irrigation.yaml     # validate only
# If the first compile fails with "invalid peer certificate" (a network that
# inspects HTTPS), export the Mac's trusted certificates and point the
# toolchain installer at them:
#   security find-certificate -a -p /Library/Keychains/System.keychain \
#     /System/Library/Keychains/SystemRootCertificates.keychain > ~/ca-bundle.pem
#   export SSL_CERT_FILE=~/ca-bundle.pem REQUESTS_CA_BUNDLE=~/ca-bundle.pem UV_NATIVE_TLS=1
~/.venvs/esphome/bin/esphome run irrigation-bench.yaml  # first flash over USB-C, later over the network
~/.venvs/esphome/bin/esphome logs irrigation-bench.yaml
```

The board's own page is at `http://irrigation.local` (or its IP), with the
web username and password from `secrets.yaml`.

## Terminal map

| Board | Connected to |
|---|---|
| R1 | 7.5 hp start: coil of the Finder 24 V DC interposing relay |
| R2–R7 | Zone 1–6 solenoids (24 V AC) |
| R8 | Fertigation solenoid (24 V AC) |
| DI1 | Water meter pulse |
| DI2 | 3-phase OK (phase-failure relay contact) |
| DI3 | Selector in AUTO |
| DI4 | Pump running (contactor aux) |
| DI5 | Overload or E-STOP tripped |
| DI6 | Fertiliser tank low float (optional) |
| RS485 A/B | Analog module A/B (address 1); AI1 = P1 before filter, AI2 = P2 after |

## What Home Assistant gets

- Actions: `run_zones(litres[6])`, `run_zone(zone, litres)`, `stop_all`,
  `clear_fault`, `dose(kg, max_s)`, `stop_dose`.
- Sensors: P1/P2 bar and loop µA, flow, water total, water owed per zone,
  every input, every relay state, state / fault / last event / last
  rejected command.
- Settings (owner only; keep off the caretaker dashboard): zones at once,
  overpressure and burst thresholds, no-flow time, resume delay, allowed
  window, fallback litres, expected flow per zone, auto-resume block,
  fallback on/off.

HA automations trigger on `sensor.irrigation_last_event` (each event is
numbered, so repeats still change state). Entity ids follow the device name
`irrigation` plus each entity's name, e.g. `sensor.irrigation_state`; the HA
package `config/packages/irrigation.yaml` relies on them.

## Bench test, step by step

Power: the 24 V plug-in adapter to the board's 7–36 V terminals. Inputs are
simulated by bridging a DI terminal to its common with a wire; the meter
with a push button.

1. Flash `irrigation-bench.yaml` over USB-C. The board appears on the LAN;
   open its page.
2. Bridge DI2 (grid) and DI3 (AUTO). Leave DI4 open for now.
3. Set "Zones at once" to 1. Run zone 1 with 200 L with
   `python scripts/bench.py run 1 200` (the page cannot start runs).
   Expect: R2 on, R1 on 3 s later.
4. Within 10 s bridge DI4 (pump running), else the board trips "pump
   commanded but not running". Press the meter button every few seconds:
   each press is 10 L. After 20 presses R1 goes off, R2 5 s later.
5. No flow: start again and don't press the button; trip 30 s after the
   pump starts.
6. Grid: start a run, open DI2: R1 off at once, R2 off after 5 s, state
   "waiting for grid". Bridge DI2 again: resumes after 3 min.
7. Zones at once = 3, run zones 1–3: R2, R3, R4 on 1 s apart.
8. Fallback: set fallback litres > 0 and leave the board without HA for
   24 h (or test the rule in `logic_test.cpp`, which already does).
9. When the analog module arrives: wire it (A–A, B–B, 24 V and 0 V), the
   signal generator in channel 2's loop, flash `irrigation.yaml`. Turn the
   generator: above 3.2 bar trips overpressure in 5 s; below 3.5 mA trips
   "P2 fault"; unplug RS485 and it trips in 10 s.
10. Check the analog module's address and baud rate with its manual if it
    doesn't answer (9600 8N1, address 1 expected). If it never answers, swap
    A and B.

## The screen (M5Stack Tough)

- Flash `irrigation-screen.yaml` over USB-C. It needs the farm Wi-Fi
  (`wifi_ssid` / `wifi_password`) and the same `irrigation_packet_key` as the
  controller; the two find each other by UDP broadcast on the LAN.
- Pages, swiped left/right: Status, Water, Zones, Run, Fertigation, Power.
  A fault opens a red page that stays until the fault is cleared from the
  phone. "STOP (hold)" at the bottom right of every page stops everything
  after a 2 s press. Back to Status after 60 s untouched.
- Manual run: Run page, tap a zone, tap an amount, "Confirm run". The
  controller applies all its rules; a refused run shows on the phone as
  "last rejected command".
- Scale calibration: read "Fertiliser tank raw" with the plate empty, then
  with a known weight (e.g. 10 × 1 L water bottles = 10 kg); put the two raw
  values and the weight into `scale_raw_empty`, `scale_raw_ref`,
  `scale_ref_kg`; reflash. "Tare" zeroes the tank's own weight.
- To check on the real device: the AXP192 power chip (external component
  `makerwolf/esphome-axp192`, model M5TOUGH) lights the screen; the scale's
  data/clock pins (swap `scale_dout` and `scale_clk` if it reads nothing).
- Not built yet: backlight dimming (needs the AXP192 brightness control,
  added once the power chip works).

## Open items

- Confirm the analog module answers at 9600 8N1, address 1.
- Confirm free header pins if the scale's Weight unit is to sit on this
  board (would add a `scale_on_board.yaml` package writing `tank_kg`).
- Fill the expected flow per zone after commissioning.
