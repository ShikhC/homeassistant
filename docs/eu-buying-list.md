# EU buying list (before the India trip)

Everything bought in the Netherlands/EU, so it can be set up and
bench-tested before February (`docs/india-trip-plan.md`). Everything else on
`docs/shopping-list.md` is bought in India. Status as of 2026-12-19.

## Bought

| Item | Qty | Note |
|---|---:|---|
| Waveshare **ESP32-S3-ETH-8DI-8RO** (Amazon.nl B0FBKH9YPM; package lists "ESP32-S3-ETH-8DI-8RO × 1", RS485, relays, antenna) | 1 | The controller |
| Waveshare **Modbus RTU Analog Input 8CH, current mode 0–20 mA** (Amazon.nl B0CLV4X7CH) | 1 | Arrives about the first week of January |
| Mean Well **HDR-60-24** (24 V 2.5 A DIN PSU) | 1 | Panel supply |
| Finder **38.51.7.024.0050** (24 V DC interposing relay) | 2 | 1 for the 7.5 hp start, 1 spare |
| WAGO **2002-1201** terminal blocks | 25 | |
| WAGO **2002-1291** end plates / **249-117** end stops / **2002-402** jumpers | 2 / 4 / 2 | |
| Noark **PHS 36T** IP65 enclosure, 36 modules (3 × 12), transparent door, DIN rails included | 1 | 535 × 319 × 144 mm |
| Ubiquiti **ETH-SP-G2** Ethernet surge protector | 2 | One at each end of the house ↔ pump-room Cat6; each needs an earth wire |
| zstg 24 V DC plug-in adapter, 5.5 × 2.5 mm, with DC screw socket | 1 | Bench power only; not for the panel |
| 4–20 mA current loop signal generator, two-wire | 1 | Bench: simulates the pressure sensors |
| FT232 USB-to-serial adapter, 3.3/5 V | 2 | 1 spare. Set to **3.3 V** before connecting a 4CH Pro R3 |
| DuPont jumper wires, female–female, 20 cm, 10-pack | 2 | |
| Behiruch ratchet ferrule crimper with 1,300 ferrules, 0.25–10 mm² | 1 | |
| Wire stripper | 1 | |
| FREI H05V-K 1.0 mm² control wire, 10 m rings: red, blue, black | 3 | Red +24 V, blue 0 V, black signals; use 1.0 mm² ferrules |
| M5Stack **Tough** | 1 | Pump-room status screen |
| M5Stack **Scale Kit** (Tinytronics) | 1 | Fertiliser tank weighing |
| Seeed SenseCAP **S2108** soil sensor | 1 | Weekly spot checks; set to IN865 |
| Seeed SenseCAP **LoRaWAN Starter Kit, EU868** (M2 gateway) | 1 | Check on the bench that the gateway accepts IN865, while it can still be returned |
| **Vemer TMC 40/24 (VN320800)** 24 V AC safety transformer, 40 VA, 3 modules | 1 | For the solenoids. Use the 24 V terminals |
| **WAGO 2002-1611** fuse terminal, 5 × 20 mm | 1 | On the transformer's 24 V output |
| **ESKA 522.020** fuse, 5 × 20 mm, 2 A time-lag (T) | 4 | 1 fitted, 3 spares |
| Cat6 patch cable, 1.5 m | 1 | Bench link from the board to the router |

## Still to buy

| Item | Qty | Where |
|---|---:|---|
| Wire marker clips 0–9 | 1 set | Amazon.nl, search "wire marker clips 0-9" or "kabelmarkeringen 0-9". Valve wires use two digits, zone then half: 21 = Z2a, 22 = Z2b |
| Waveshare **Modbus RTU Relay (D)**, 8 relays + 8 inputs, 7–36 V DC, DIN rail (SKU 26517) | 1 | Drives the 6 b valves for subzone control (spec §5.4); 2 relays spare. [Waveshare](https://www.waveshare.com/modbus-rtu-relay-d.htm) $34.99 or [RobotShop NL](https://eu.robotshop.com/nl/products/waveshare-industrial-modbus-rtu-8-ch-relay-module-w-digital-input-rs485-interface) €38.49 (on demand). Must be the **(D)**. Set address 2 and turn off input-to-relay linkage before adding it to the line |
| Waveshare **USB TO RS485 (B)**, industrial, CH343G, USB-A | 1 | Sets the relay module's address and linkage from the laptop. [Amazon.nl](https://www.amazon.nl/dp/B0B87YJLJQ). On Windows it needs the WCH CH343 driver (shows as a COM port). The FT232 adapters already bought are TTL, not RS485. Add a USB-C to USB-A adapter if the laptop has only USB-C |
| WAGO **2002-1201** terminal blocks | +10 | Own terminal for each b solenoid, plus spares. [RS NL](https://nl.rs-online.com/web/p/din-rail-terminal-blocks/5076535) pack of 10, or [Elektramat](https://www.elektramat.nl/wago-rijgklem-1-etage-2-draads-veerklemaansluiting-2-5mm-grijs-2002-1201/) |
| WAGO **2002-402** 2-way jumpers | +10 | Link a and b terminals while both share one relay; pull to split. [RS](https://uk.rs-online.com/web/p/din-rail-terminal-accessories/5076591) pack of 10 (same stock no. on nl.rs-online.com) |

## Check at home

- USB-C **data** cable (not charge-only), for flashing the board.
- Multimeter, for polarity and 24 V checks.

## Optional, not decided

| Item | Note |
|---|---|
| Samsung Galaxy Tab A9+, 11" (€285, [Coolblue](https://www.coolblue.nl/en/product/940715/samsung-galaxy-tab-a9-plus-11-inches-64gb-wifi-gray.html)) | House status screen; compare with Indian prices first |

## Already owned before this list: pack these

Sonoff devices (all), MS01 × 4, RL560 × 4, THR320D × 3, POWR320D, SWV-ZF2E,
Aqara flood sensor, the small siren. Tools: small screwdrivers.

## Buying notes, for spares and replacements

- **Controller:** ESP32-S3-ETH-8DI-8RO, or its PoE twin
  ESP32-S3-POE-ETH-8DI-8RO. Not the look-alikes: **-8DI-8RO-C** (CAN, not
  RS485), **-8DI-8DO** (DC transistor outputs, can't switch 24 V AC
  valves), **RP2350-ETH-8DI-8RO** (different chip; the ESPHome design
  doesn't carry over), or the **Modbus POE ETH Relay (B)** (fixed firmware).
- **Analog module:** the **"Analog Acquisition", current mode** variant (A).
  Not the voltage-mode variant (B), the **Analog Output** (DA) module, the
  **Digital Input & Output** (Darlington) module, or third-party PWM input
  modules.
- **Terminals:** stay with WAGO 2002; their accessories don't fit 2001 or
  other brands.
- **Fuses:** 5 × 20 mm, 2 A, **time-lag (T)**, never fast-blow (F).
