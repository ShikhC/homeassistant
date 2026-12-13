# EU buying list (before the India trip)

Everything to buy in the Netherlands/EU, so it can be set up and
bench-tested before February (`docs/india-trip-plan.md`). Prices are what
the shops listed in December 2026; check stock and shipping before
ordering. Everything else on `docs/shopping-list.md` is bought in India.

## A. Must buy: controller and bench test

| # | Item | Qty | Price seen | Where |
|---|---|---:|---:|---|
| 1 | Waveshare **ESP32-S3-ETH-8DI-8RO** (the RS485 version) | 1 | €49.95 | [OpenELAB NL](https://openelab.io/nl/products/waveshare-industrial-8-channel-esp32-s3-wifi-relay-eth-8di-8ro-module-rs485) · [Hestore NL](https://www.hestore.eu/nl/prod_10051528.html) · [Eckstein DE, €53.55](https://eckstein-shop.de/waveshare-esp32-s3-eth-8di-8ro-8-channel-wifi-relay-module-31130) |
| 2 | Waveshare **Modbus RTU Analog Input 8CH** | 1 | €25–40 | [ELTY PL, €25.16](https://elty.pl/en_US/p/Module-8-Analogue-inputs-Voltage-measurement-0-10V-Current-measurement-0-20mA-RS485-Modbus-RTU/3927) · [MEK Automatisering NL, €40](https://mekautomatisering.com/collections/waveshare) · [Waveshare, $24.99](https://www.waveshare.com/product/modbus-rtu-analog-input-8ch.htm) |
| 3 | Mean Well **HDR-60-24** DIN-rail PSU, 24 V 2.5 A | 1 | €18.21 | [Reichelt](https://www.reichelt.com/nl/nl/shop/product/schakelvoeding_din-montage_60_w_24_v_2_5_a-203001) |
| 4 | **4–20 mA signal generator** (2-wire current loop) | 1 | €48.58 | [bol.com](https://www.bol.com/nl/nl/p/hoge-precisie-4-20ma-current-loop-signaalgenerator-voor-twee-draad-transducer-test-en-kalibratie/9300000384450713/). Cheaper (about €10–15) on AliExpress if you can wait for shipping |
| 5 | **USB-to-serial adapter**, 3.3 V | 1 | a few € | [Tinytronics FT232 3.3/5 V](https://www.tinytronics.nl/en/communication-and-signals/serial/usb/ft232-3.3-5v-ttl-usb-serial-port-adapter-with-cable) · [Tinytronics CP2102 3.3 V](https://www.tinytronics.nl/en/communication-and-signals/serial/usb/waveshare-cp2102-ttl-usb-to-serial-converter-usb-a-3.3v) |
| 6 | DuPont jumper wires, female–female, 20 cm | 1 pack | a few € | [Tinytronics](https://www.tinytronics.nl/en/cables-and-connectors/cables-and-adapters/prototyping-wires/dupont-compatible-and-jumper/dupont-jumper-wire-female-female-20cm-10-wires) |
| 6a | 24 V DC plug-in power adapter, 1 A or more, with bare or screw-terminal leads | 1 | about €10–15 | Any electronics shop. Powers the bench test without wiring the DIN PSU to mains on a desk |
| 6b | Ethernet surge protector (shielded, earthed, e.g. Ubiquiti ETH-SP-G2 class) | 2 | about €15–25 each | One at each end of the house ↔ pump-room Cat6 |

Notes:

- **Item 1:** buy **ESP32-S3-ETH-8DI-8RO** or its PoE twin
  **ESP32-S3-POE-ETH-8DI-8RO**. Not these look-alikes:
  - **-8DI-8RO-C**: CAN instead of RS485, so the analog module can't
    connect.
  - **-8DI-8DO**: transistor outputs (DC, up to 500 mA) instead of relays,
    so they can't switch the 24 V AC solenoids.
  - **RP2350-ETH-8DI-8RO**: same relays and RS485, but a Raspberry Pi
    RP2350 chip, so the ESPHome design doesn't carry over.
- **Item 2:** choose the **"8-Ch Current Mode, 0~20mA"** variant (version
  A). The "Voltage Mode, 0~10V" variant (B) needs jumpers and settings
  changed. Not the "Analog **Output**" (DA) module, the "Digital Input &
  Output" (Darlington) module, or third-party "PWM input" modules.
- **Optional expansion:** Waveshare **Modbus RTU 8-Ch Relay Module (D)**
  (relays 10 A 250 V AC, RS485, flash-on/flash-off, 8 own inputs), or the
  16-channel version if phase 2 is near. Set its address to 2 and turn off
  its input-to-relay "linkage" mode on the bench.
- **Item 3** goes into the panel. For the bench, use the plug-in adapter
  (6a) instead: wiring a DIN supply to mains on a desk is a shock risk.
- **Item 5:** set the adapter to **3.3 V** before connecting it to a 4CH Pro
  R3; 5 V damages the chip. If the 4CH Pro's programming holes have no
  pins, solder a 4-pin header or hold pins in place while flashing.

Subtotal: about €150–170 plus shipping.

## B. Recommended: pre-build the 24 V side of the panel

Lets the electrician in India connect mains and field cables to a finished,
labelled unit.

| # | Item | Qty | Price seen | Where |
|---|---|---:|---:|---|
| 7 | Finder **38.51.7.024.0050** interposing relay, 24 V DC coil, DIN, with LED | 2 | about €10–15 each | 1 for the 7.5 hp start, 1 spare.  [Elektramat](https://www.elektramat.nl/finder-38-schakelrelais-24vdc-led-6a-1no-nc-38-51-7-024-0050/) · [Tameson NL](https://tameson.nl/products/finder-38-51-interface-relais-6a-24vdc-met-led-38-51-7-024-0050-e3vtg) · [Reichelt](https://www.reichelt.com/de/en/shop/product/coupling_relay_narrow_250_v_24_v-28317) |
| 8 | DIN rail TS35, about 50 cm | 1 | a few € | Reichelt or Conrad, search "DIN rail TS35" |
| 9 | DIN terminal blocks, 2.5 mm² (WAGO 2002 series), with end plates and jumpers | ~20 | about €1–3 each | Reichelt or Conrad, search "WAGO 2002-1201" |
| 10 | Ferrule crimping pliers with assorted ferrules | 1 set | about €20–30 | [Reichelt, LogiLink with 1,200 ferrules](https://www.reichelt.com/ie/en/shop/product/ferrule_crimping_pliers_230_mm_with_1200_ferrules-322844) · [bol.com kit](https://www.bol.com/nl/nl/p/solidchoice-ferrule-crimping-tool-kit-met-24-soorten-ferrules/9300000370072256/) |
| 11 | Wire labels or a label maker, 0.75 mm² control wire in a few colours | — | a few € | Any hardware shop |

**Enclosure (optional here):** an IP65 surface-mount box with 36 modules in
3 rows of 12 comes with its own DIN rails, so the whole low-voltage panel
can be built and tested in its final box and carried as one unit. If you
take this, skip item 8 (loose rail).

| # | Item | Qty | Price seen | Where |
|---|---|---:|---:|---|
| 11c | DIN fuse terminal for 5 × 20 mm fuses, plus 2 A slow-blow (T2A) fuses | 1 + 5 fuses | a few € | Reichelt / Conrad, search "fuse terminal block 5x20 DIN". On the transformer's 24 V output, so a shorted or cut valve cable blows a cheap fuse instead of the transformer |
| 11a | IP65 surface-mount enclosure, 36 modules (3 × 12), plastic, with DIN rails (Noark PHS 36T) | 1 | €47.20 | [e-altamira.nl](https://e-altamira.nl/nl_NL/p/Opbouwverdeelkast-IP65-312-modules-3-rijen%2C-kunststof-behuizing/5023) · alternative: [ETI DIDO 36, €69.87](https://www.elektrototaalmarkt.nl/eti-installatiekast-installatiekast-leeg-4201185) |
| 11b | DIN-rail 24 V AC safety transformer, **40 VA: Hager ST314** (230 V → 12/24 V AC, 4 modules). Step up to **63 VA** (Hager ST315, Eaton 60 VA, Legrand 044222) only if the chosen solenoids draw a lot at switch-on | 1 | check the listing | [Elektramat (Hager ST314)](https://www.elektramat.nl/hager-veiligheidstrafo-230v-12-24v-40va-4-modules-din-rail-st314/) · [Oosterberg (Hager ST range)](https://webshop.oosterberg.nl/catalogus/transformatoren-st) · [Schuurman (Eaton 60 VA)](https://www.schuurman-et.nl/nl-NL/12827/trafo-230v24v-60va.html). Also fine: **Vemer TMC 40/24 (VN320800)**, 40 VA, 3 modules, continuous duty. Use the **24 V** terminals. Required (Jain supplies no electrical parts). Sized for up to 3 zone valves + fertigation held open, with the controller opening valves 1 s apart. Check the solenoids' holding and inrush current once chosen |

Each row holds 12 modules, about 21 cm. Check the Waveshare board's width
fits one row. Keep the mains-side protection (RCBO/MCB, surge protector)
for India, where the electrician can source and replace it.

Subtotal: about €50–70, or about €100–180 with the enclosure and transformer.

## C. Optional: house status screen

| # | Item | Qty | Price seen | Where |
|---|---|---:|---:|---|
| 12 | **Samsung Galaxy Tab A9+**, 11", 64 GB, Wi-Fi | 1 | €285 | [Coolblue](https://www.coolblue.nl/en/product/940715/samsung-galaxy-tab-a9-plus-11-inches-64gb-wifi-gray.html) |
| 13 | Wall mount and a long USB-C cable | 1 | — | Any shop |

- Its **Battery protection** setting stops charging at 85 %, which matters
  for a tablet left on charge in a hot room.
- Runs HA through Fully Kiosk Browser (a small one-time licence for the
  Plus features).
- Compare with the price in India before buying; it's the easiest item on
  this list to buy there instead.

## D. Already owned: pack these

Sonoff devices (all), MS01 × 4, RL560 × 4, THR320D × 3, POWR320D, SWV-ZF2E,
Aqara flood sensor, S2108 and the SenseCAP LoRaWAN kit, M5Stack Tough and
Scale Kit, the small siren. Tools: multimeter, small screwdrivers, USB-C
cable.
