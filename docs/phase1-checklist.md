# Phase 1 checklist

Tick in order. Each step names its runbook.

## Before going to the farm
- [ ] Buy UPS, 5 V USB adapter, weather hoods (docs/shopping-list.md).
- [ ] Install the Companion app and Tailscale on every phone.
- [x] `scripts/validate.sh` passes on the Mac.

## On the farm
- [ ] UPS installed; server, router, modem on it (addons/nut.md hardware).
- [x] Repo pushed to GitHub; Terminal & SSH app installed; repo cloned to
      `/config/farm` and `sh scripts/apply.sh` run; `secrets.yaml` created
      (addons/github-pull.md).
- [x] Developer Tools → YAML → Check configuration → "Configuration valid".
- [x] Settings → System → Restart.
- [x] Mosquitto (addons/mosquitto.md).
- [x] Dongle Max coordinator mode and IP (addons/dongle-max.md).
- [x] Zigbee2MQTT installed and started (addons/zigbee2mqtt.md "Install").
- [x] Z2M first start verified: no `GENERATE` left in the file on the box,
      backup `z2m-network-created` taken. The repo's Z2M file is never
      copied again after this tick.
- [x] HACS + Mushroom (addons/hacs.md). Sidebar "Farm" opens.
- [ ] Tailscale (addons/tailscale.md). Phone loads HA on mobile data.
- [ ] NUT (addons/nut.md). `sensor.ups_status` = Online.
- [ ] Edit `config/packages/notifications.yaml` in the repo: replace
      `mobile_app_phone_1` with each real `mobile_app_<device>` action; push;
      on the box `git pull && sh scripts/apply.sh`; restart.

## Pair devices (addons/zigbee2mqtt.md "Pair and name")
Order: `living`, `bedroom`, `kitchen`, `toilet_first`, `ext_north`,
`ext_east`, `ext_south`, `ext_west`, `bathroom_ground`, `storage`,
`stairwell`, `roof`, `siren`, `pump`, `pump_2hp`, then `door_main`,
`door_storage`, `door_stairs`, `door_roof`, `door_pump_room`,
`door_balcony`, `presence_north`, `presence_east`, `presence_south`,
`presence_west`, `flood_pump_room`, `climate_pump_room`,
`storage_buttons_a`, `storage_buttons_b`, `garden_tap`.
The storage fans (`storage_fans_a`, `storage_fans_b`) are 4CH Pro R3 on
ESPHome, not Zigbee; they are flashed and adopted in the ESPHome add-on.
The irrigation devices follow the irrigation spec.
- [ ] Each device renamed in Z2M, `status: paired` in `inventory/devices.yaml`.
- [ ] Settings → Areas: create Exterior North/East/South/West, Living Room,
      Bedroom, Kitchen, Toilet, Ground Bathroom, Storage, Stairwell, Roof,
      Pump Room, Utility; assign each Z2M device to its area.
- [ ] Z2M map: every battery device has a router neighbour.

## Acceptance (spec §10)
- [ ] Tap "Living light" on the Farm dashboard: light toggles within 1 s.
- [ ] Open `door_main`: `binary_sensor.door_main_contact` goes `on` in HA.
- [ ] Walk past `presence_east`: `binary_sensor.presence_east_occupancy` goes `on`.
- [ ] Pull UPS mains: `sensor.ups_status` = On Battery within 30 s; restore.
- [ ] Developer Tools → Actions → `notify.security_phones` with message
      "test": every phone receives it on mobile data.
- [ ] Settings → System → Backups → create a full backup named "phase1".

## Export back to the repo
- [ ] Share `/config/zigbee2mqtt/devices.yaml` (addons/github-pull.md
      "Sending files back").
- [ ] Commit `inventory/devices.yaml` and regenerated `docs/device-inventory.md`.
