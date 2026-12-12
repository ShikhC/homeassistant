# Device inventory

Generated from `inventory/devices.yaml` by `scripts/inventory.py --write`. Do not edit by hand.

## Budget

| Model | Owned | Assigned (owned) | To buy | Spare |
|---|---:|---:|---:|---:|
| MINI-ZB2GS | 6 | 6 | 0 | 0 |
| MINI-ZB1GS | 3 | 3 | 0 | 0 |
| ZBMINIR2 | 4 | 4 | 0 | 0 |
| BASIC-ZB1GSP | 2 | 2 | 0 | 0 |
| SNZB-03PR2 | 4 | 4 | 0 | 0 |
| SNZB-04PR1 | 4 | 4 | 0 | 0 |
| SNZB-04P | 4 | 2 | 0 | 2 |
| SNZB-02WD | 2 | 1 | 0 | 1 |
| SNZB-01P | 2 | 2 | 0 | 0 |
| SJCGQ11LM | 1 | 1 | 0 | 0 |
| SWV-ZF2E | 1 | 1 | 0 | 0 |
| PoE-Dongle-Max | 1 | 1 | 0 | 0 |
| 3PH-METER | 0 | 0 | 1 | 0 |
| 4CH-PRO-R3 | 4 | 2 | 0 | 2 |
| THR320D | 3 | 1 | 0 | 2 |
| POWR320D | 1 | 0 | 0 | 1 |
| WS-ESP32-S3-8DI-8RO | 0 | 0 | 1 | 0 |
| WS-MODBUS-AI8 | 0 | 0 | 1 | 0 |

Relay outputs assigned: 37. Spare outputs: `storage_fans_b.l2`, `storage_fans_b.l3`, `storage_fans_b.l4`.

## Devices

| Name | Model | Status | Location | Outputs |
|---|---|---|---|---|
| `coordinator` | PoE-Dongle-Max | owned | First floor ceiling |  |
| `ext_north` | MINI-ZB2GS | owned | Exterior North | l1: porch light, l2: floodlight |
| `ext_east` | MINI-ZB2GS | owned | Exterior East | l1: porch light, l2: floodlight |
| `ext_south` | MINI-ZB2GS | owned | Exterior South | l1: porch light, l2: floodlight |
| `ext_west` | MINI-ZB2GS | owned | Exterior West | l1: porch light, l2: floodlight |
| `living` | MINI-ZB2GS | owned | Living room | l1: light, l2: fan |
| `bedroom` | MINI-ZB2GS | owned | Bedroom | l1: light, l2: fan |
| `kitchen` | MINI-ZB1GS | owned | Kitchen | l1: light |
| `toilet_first` | MINI-ZB1GS | owned | First-floor toilet | l1: light |
| `bathroom_ground` | MINI-ZB1GS | owned | Ground bathroom | l1: light |
| `storage` | ZBMINIR2 | owned | Storage | l1: lights |
| `stairwell` | ZBMINIR2 | owned | External stairwell | l1: light |
| `roof` | ZBMINIR2 | owned | Roof | l1: light |
| `siren` | ZBMINIR2 | owned | Utility | l1: roof siren + indoor siren on inverter circuit |
| `pump` | BASIC-ZB1GSP | owned | Pump room | l1: 7.5 hp kill switch in AUTO path |
| `pump_2hp` | BASIC-ZB1GSP | owned | Pump room | l1: 2 hp starter coil circuit |
| `storage_fans_a` | 4CH-PRO-R3 | owned | Storage (Wi-Fi ESPHome) | l1: fan 1, l2: fan 2, l3: fan 3, l4: fan 4 |
| `storage_fans_b` | 4CH-PRO-R3 | owned | Storage (Wi-Fi ESPHome) | l1: fan 5, l2: spare, l3: spare, l4: spare |
| `irrigation` | WS-ESP32-S3-8DI-8RO | to_buy | Pump room panel (Ethernet ESPHome) | l1: 7.5 hp start via interposing relay, l2: zone 1, l3: zone 2, l4: zone 3, l5: zone 4, l6: zone 5, l7: zone 6, l8: fertigation |
| `irrigation_ai` | WS-MODBUS-AI8 | to_buy | Pump room panel (RS485 to irrigation) |  |
| `presence_north` | SNZB-03PR2 | owned | Exterior North |  |
| `presence_east` | SNZB-03PR2 | owned | Exterior East |  |
| `presence_south` | SNZB-03PR2 | owned | Exterior South |  |
| `presence_west` | SNZB-03PR2 | owned | Exterior West |  |
| `door_storage` | SNZB-04PR1 | owned | Storage door |  |
| `door_main` | SNZB-04PR1 | owned | Main first-floor door |  |
| `door_stairs` | SNZB-04PR1 | owned | Stairwell ground door |  |
| `door_roof` | SNZB-04PR1 | owned | Roof door |  |
| `door_pump_room` | SNZB-04P | owned | Pump-room mesh door |  |
| `door_balcony` | SNZB-04P | owned | Balcony door |  |
| `flood_pump_room` | SJCGQ11LM | owned | Pump-room extension floor |  |
| `climate_pump_room` | SNZB-02WD | owned | Pump-room electrical room |  |
| `storage_buttons_a` | SNZB-01P | owned | By the storage door |  |
| `storage_buttons_b` | SNZB-01P | owned | By the storage door |  |
| `garden_tap` | SWV-ZF2E | owned | Kitchen garden tap |  |
| `soil_indicator` | THR320D | owned | Pump-room electrical room (Wi-Fi; MS01 in the indicator zone) |  |
| `pump_meter` | 3PH-METER | to_buy | Pump room (optional |  |

## Wishlist (priority order)

- SNZB-03PR2 — Storage interior
