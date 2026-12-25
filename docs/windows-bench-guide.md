# Bench guide: flashing and testing the ESP devices on Windows

Step by step, on a Windows 10 or 11 laptop, in the Netherlands, with no
Home Assistant. Goal: every ESP device flashed and tested before the India
trip, so the farm's HA only has to adopt them.

| Device | Firmware | When |
|---|---|---|
| Pump-room controller (Waveshare ESP32-S3-ETH-8DI-8RO) | `esphome/irrigation-bench.yaml`, later `irrigation.yaml` | Now (part B) |
| Pump-room screen (M5Stack Tough) | `esphome/irrigation-screen.yaml` | After the controller (part C) |
| Analog module (Waveshare Modbus RTU Analog Input 8CH) | no firmware; read by the controller | When it arrives, early January (part D) |
| 4 × Sonoff 4CH Pro R3 (storage fans) | config not written yet | Later (part E) |

Every command below is typed in **PowerShell**. Paths assume the repository
is at `C:\ha`.

**Safety:** everything in this guide runs on the 24 V bench adapter. Nothing
is connected to 230 V, the transformer stays in its box, and no pump or
solenoid is wired. The 230 V side is built later, inside the closed panel.

---

## Part A. Set up the laptop (once, about 1 hour)

### A1. Install the tools

1. **Python 3.12** from python.org. On the first screen of the installer
   tick **"Add python.exe to PATH"**. Or in PowerShell:
   `winget install Python.Python.3.12`
2. **Git for Windows**: `winget install Git.Git`
3. Close and reopen PowerShell, then check both:

```powershell
py --version
git --version
```

### A2. Allow long paths

The ESP32 toolchain makes very deep folders, and Windows refuses paths over
260 characters unless long paths are on. Open **PowerShell as
administrator** (right-click, Run as administrator) once:

```powershell
New-ItemProperty -Path "HKLM:\SYSTEM\CurrentControlSet\Control\FileSystem" -Name LongPathsEnabled -Value 1 -PropertyType DWORD -Force
git config --system core.longpaths true
```

Restart the laptop afterwards.

### A3. Get the repository

```powershell
git clone https://github.com/ShikhC/homeassistant.git C:\ha
cd C:\ha
```

The repository is private: when Git asks, sign in to GitHub in the browser
window it opens. Keep it at `C:\ha`: a short path with no spaces avoids the
build errors above. Later, `git pull` in `C:\ha` brings in changes.

### A4. Install ESPHome

```powershell
py -m venv C:\esphome-venv
C:\esphome-venv\Scripts\python -m pip install --upgrade pip
C:\esphome-venv\Scripts\pip install esphome==2026.11.3
```

That version is the one the configs were compiled with. Allow scripts in
this user's PowerShell once, so the environment can be switched on:

```powershell
Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
```

From now on, start every session with:

```powershell
cd C:\ha\esphome
C:\esphome-venv\Scripts\Activate.ps1
```

The prompt then starts with `(esphome-venv)`, and `esphome` and `python`
are the right ones.

If your Windows user name has a space or a non-English letter in it, point
the toolchain at a plain folder before the first build:

```powershell
setx PLATFORMIO_CORE_DIR C:\pio
```

Then close and reopen PowerShell.

### A5. Bring the secrets across

`esphome/secrets.yaml` holds the device keys and passwords. It is
deliberately **not in git**, so the clone does not have it. Copy it from the
Mac to `C:\ha\esphome\secrets.yaml` by USB stick or your password manager,
never by email or chat. Use the same file, not a new one: the controller,
the screen and later the farm's HA must share the same keys.

Then open it in Notepad and change `irrigation_web_username`, which still
has the example value.

### A6. USB drivers

| Device | USB chip | Driver |
|---|---|---|
| Waveshare controller | ESP32-S3's own USB | None: built into Windows 10/11 |
| M5Stack Tough | CH9102 | WCH **CH343SER** driver from wch-ic.com |
| FT232 adapters (for the 4CH Pros) | FTDI | Usually installed by Windows Update; otherwise the FTDI VCP driver |
| Waveshare USB to RS485 (B) | CH343G | Same WCH **CH343SER** driver |

To find a device's port: plug it in, open **Device Manager**, expand
**Ports (COM & LPT)**, and note the `COMx` that appears.

### A7. First build (no board needed)

```powershell
esphome config irrigation-bench.yaml
esphome compile irrigation-bench.yaml
```

`config` checks the file in seconds. The first `compile` downloads the
toolchain (about 1 GB) and takes 10 to 20 minutes; later builds take a
minute or two. It must end with `SUCCESS`.

---

## Part B. The pump-room controller

### B1. Bench wiring

| From | To | Note |
|---|---|---|
| 24 V plug-in adapter **+** | Board power terminal **V+** (7–36 V) | Check polarity with the multimeter before plugging in |
| 24 V adapter **−** | Board power terminal **GND** | |
| Cat6 patch cable | Board Ethernet port ↔ your home router | |
| USB-C **data** cable | Board ↔ laptop | A charge-only cable shows no COM port |
| Short wire | DI2 ↔ DI common | "3-phase OK" |
| Short wire | DI3 ↔ DI common | "Selector in AUTO" |
| Push button | DI1 ↔ DI common | Water meter: each press is 10 L |
| Spare wire, loose | DI4 | "Pump running": bridge it by hand during the tests |

Nothing on the relay terminals. You hear each relay click, and the board's
relay LEDs show which ones are on.

### B2. First flash

```powershell
esphome run irrigation-bench.yaml --device COM5
```

Use your own COM number from A6. If the upload can't connect: hold the
board's **BOOT** button, tap **RESET**, release BOOT, and run the command
again.

After the upload, ESPHome shows the board's log. Look for:

- the Ethernet link coming up, with an IP address (note it);
- the relay chip (PCA9554) found, with no "failed" line;
- the time set (from the internet, then kept by the board's clock).

Press `Ctrl+C` to leave the log.

From now on, later flashes go over the network:

```powershell
esphome run irrigation-bench.yaml --device irrigation.local
```

If `irrigation.local` does not resolve, use the IP address instead. To see
the log again: `esphome logs irrigation-bench.yaml --device irrigation.local`.

### B3. The board's own page

Open `http://irrigation.local` (or the IP) in a browser, with the web
username and password from `secrets.yaml`. You see every input, the
pressures (zero on the bench), the state and fault texts, the settings, and
the **Stop all** and **Clear fault** buttons.

Check the inputs: DI2 and DI3 show on; press the meter button and "Water
total" goes up by 10 L.

### B4. Starting test runs without HA

The board's page cannot start a run; at the farm, HA or the screen does. On
the bench, `scripts\bench.py` sends the same commands HA would, from the
laptop. Open a **second PowerShell** for it and keep the log running in the
first:

```powershell
cd C:\ha
C:\esphome-venv\Scripts\Activate.ps1
python scripts\bench.py status
python scripts\bench.py run 1 200
python scripts\bench.py stop
python scripts\bench.py clear
```

`run 1 200` means zone 1, 200 litres. `runs 200 200 200 0 0 0` runs several
zones at once. Add `--host 192.168.x.x` if `irrigation.local` does not
resolve. After each command it prints the state, fault, last event, the
inputs and the water total.

### B5. Bench test

Do these in order; each one checks a safety rule. "State" and "Fault" are on
the board's page and in `bench.py status`.

| # | Do | Expect |
|---|---|---|
| 1 | Set "Zones at once" to 1 on the page. `bench.py run 1 200` | Relay 2 (zone 1) clicks on, relay 1 (pump) 3 s later |
| 2 | Within 10 s of the pump relay, bridge DI4 (pump running). Press the meter button about every 5 s, starting straight away | Each press is 10 L. After 20 presses relay 1 goes off, relay 2 about 5 s later. State back to idle |
| 3 | `run 1 200`, bridge DI4, then **don't** press the button | Fault "no flow after pump start" about 30 s after the pump relay. Both relays off. `bench.py clear` |
| 4 | `run 1 200` and leave DI4 open | Fault "pump commanded but not running" after 10 s. `clear` |
| 5a | Run as in 2, then stop pressing the button for longer than "No-flow trip after" (20 s) | Fault "no flow while running". `clear` |
| 5 | `run 1 200`, bridge DI4, then remove the DI2 wire (grid lost) | Relay 1 off at once, relay 2 after 5 s, state "waiting for grid". Put DI2 back: resumes after 3 min |
| 6 | Remove the DI3 wire during a run (selector out of AUTO) | Fault "selector left AUTO during a run". Put DI3 back, `clear` |
| 6a | With DI3 removed, `run 1 200` | Refused: "Last rejected command" says the selector is not in AUTO |
| 7 | Set "Zones at once" to 3. `runs 200 200 200 0 0 0` | Relays 2, 3, 4 on 1 s apart, then the pump |
| 8 | "Zones at once" 3, `runs 100 100 100 100 0 0` | Zones 1–3 run together; zone 4 runs on its own after they finish. Never more than 3 open |
| 8a | Trip any fault, then `run 1 200` without clearing | Refused: "fault latched: clear it first" |
| 9 | During a run, press **Stop all** on the page | Everything off |
| 10 | Unplug the 24 V adapter during a run, plug it back | Comes back idle with all relays off; the run is not restarted by itself |

If any step behaves differently, stop and note what the log shows: the rule
is in `esphome/irrigation_logic.h` and can be fixed before the trip.

---

## Part C. The pump-room screen (M5Stack Tough)

1. Install the CH343SER driver (A6), plug the Tough in by USB-C, note its
   COM port.
2. `secrets.yaml` must have your **home** Wi-Fi in `wifi_ssid` and
   `wifi_password` for the bench. Change them to the farm Wi-Fi before the
   trip and flash again.
3. Flash:

```powershell
cd C:\ha\esphome
esphome run irrigation-screen.yaml --device COM6
```

4. Check, in this order:
   - the screen lights up (if it stays dark, the power-chip component is the
     suspect: note the log lines that mention AXP192);
   - touch responds: swipe between the pages Status, Water, Zones, Run,
     Fertigation and Power;
   - it finds the controller: Status shows the controller's state, not "no
     link" (both must be on the same home network);
   - Run page: tap a zone, an amount, **Confirm run**: the controller starts
     it, as with `bench.py`;
   - hold **STOP** for 2 s: everything stops.
5. Scale (once the load cell is on the Tough's Port A):
   - empty plate: read "Fertiliser tank raw" in the log;
   - put 10 kg on it (10 one-litre bottles of water): read it again;
   - write both numbers and `10` into `scale_raw_empty`, `scale_raw_ref`
     and `scale_ref_kg` at the top of `irrigation-screen.yaml`, and flash
     again;
   - if it reads nothing at all, swap `scale_dout` and `scale_clk`.

---

## Part D. The analog module (early January)

1. Wire it to the controller on the bench:

| Analog module | Controller / bench |
|---|---|
| A | RS485 A |
| B | RS485 B |
| + (power) | 24 V adapter + |
| − (power) | 24 V adapter − |
| Channel 1 and channel 2 loops, in series | Signal generator in 4–20 mA mode. Both channels must carry a valid signal, or the board trips "P1 fault" |

2. Flash the **farm build**, which turns the pressure checks on:

```powershell
esphome run irrigation.yaml --device irrigation.local
```

3. Set the signal generator to its **active / source** output: the module
   only measures the current, nothing in the loop powers it. Loop: generator
   + → CH1 AIN+ → CH1 AIN− → CH2 AIN+ → CH2 AIN− → generator −. Leave the
   CH1 and CH2 current jumpers on (they're on from the factory).
4. Check the readings **idle** (no run): `bench.py status` shows the loop
   currents and pressures. 4 mA shows 0 bar and 12 mA about 5 bar on both
   (4–20 mA is 0–10 bar). Don't do the 4 mA check during a run: 0 bar with
   fast meter taps looks like a burst pipe and trips "burst" after 30 s.
5. The pressure trips only run during a run, so start one each time as in B5
   step 2 (`bench.py run 1 200`, DI4 bridged, meter button pressed):
   - set 6 mA (1.25 bar) and start a run: it runs normally;
   - turn it up past 3.2 bar (about 9.1 mA): fault "overpressure on P2"
     after 5 s;
   - turn it below 3.5 mA: fault "pressure sensor P1 fault" (P1 is checked
     first; both see the same signal);
   - unplug the RS485 wires during a run: fault "no reply from the analog
     module" after 10 s.
6. If the module never answers: swap A and B. If it still doesn't, plug the
   **USB to RS485 (B)** adapter into the laptop and read the module's
   address and baud rate with a free Modbus tool (QModMaster or Modbus
   Poll's trial). Expected: address 1, 9600 baud, 8N1.

---

## Part E. The 4CH Pro R3s (storage fans)

Their ESPHome config is not written yet; it comes as its own file in
`esphome/`. What flashing them will involve, so the parts are ready:

- the FT232 adapter **switched to 3.3 V** (5 V damages the chip);
- four wires to the 4CH Pro's programming pads: 3.3 V, GND, TX, RX (TX to
  RX, RX to TX);
- holding the board's button while powering it from the adapter, to enter
  flashing mode;
- **never** connected to 230 V while the adapter is attached.

After the first flash over the wires, each one updates over Wi-Fi like the
others.

---

## Problems and fixes

| Symptom | Fix |
|---|---|
| `esphome` is not recognised | Run `C:\esphome-venv\Scripts\Activate.ps1` first |
| `Activate.ps1 cannot be loaded because running scripts is disabled` | `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` |
| Build fails with "path too long" or "file name too long" | Part A2, then restart; keep the repo at `C:\ha` |
| Build fails with "invalid peer certificate" (a network that inspects HTTPS) | `C:\esphome-venv\Scripts\pip install pip-system-certs`, which makes Python trust the Windows certificate store, then build again |
| No COM port appears | Use a USB **data** cable; install the driver from A6; try another USB port |
| Upload fails: "Failed to connect" | BOOT + RESET as in B2, then retry |
| `irrigation.local` not found | Use the IP from the log or from the router's device list |
| Windows Firewall asks about Python | Allow on **private** networks only |
| `bench.py` says "irrigation_api_key not found" | `esphome\secrets.yaml` is missing or not copied (A5) |
| The screen shows "no link" | The screen and controller must be on the same network, with the same `irrigation_packet_key` |

## Before the trip: done when

- [ ] Controller: bench tests B5 1–10 all pass on `irrigation-bench.yaml`.
- [ ] Analog module: tests D3 pass on `irrigation.yaml`, which is what goes to the farm.
- [ ] Screen: lights up, touch, link, manual run, STOP, scale calibrated.
- [ ] Screen re-flashed with the **farm** Wi-Fi.
- [ ] 4CH Pros flashed and their relays click from their own pages.
- [ ] `secrets.yaml` backed up somewhere safe (password manager), as it isn't in git.
