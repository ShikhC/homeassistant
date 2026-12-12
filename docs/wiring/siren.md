# Siren wiring

Parts: ZBMINIR2 (friendly name `siren`); the main roof siren (220 V
electronic hooter or motor siren, to buy); the small 220 V siren already
owned, used indoors or at the caretaker's quarters; a circuit from the house
inverter's backed-up distribution with its own MCB.

```
 Inverter L (via MCB) ──► ZBMINIR2 L_in       ZBMINIR2 L_out ──┬──► Roof siren L
 Inverter N           ──► ZBMINIR2 N    and                    └──► Small siren L
                                              Inverter N     ──┬──► Roof siren N
                                                               └──► Small siren N
```

- Both sirens run in parallel from the one relay output. Check the combined
  current, including a motor siren's start-up surge, against the ZBMINIR2's
  rating; if it's over, let the ZBMINIR2 drive a contactor that feeds the
  sirens.

- Power comes from the inverter so the siren sounds during a grid cut. The
  coordinator, HA server and router are on the inverter too.
- ZBMINIR2 S1/S2 input: leave disconnected; `detach_relay_mode` is ON in
  Zigbee2MQTT so a wall switch can never silence the siren. Optional: a
  momentary push button on S1 becomes a panic button in Phase 2.
- Mount the roof siren high and under cover, its cable inside the wall or
  in conduit so it can't be cut from outside; the ZBMINIR2 indoors in a
  junction box. Outdoor cable through a gland, with a drip loop below the
  siren.
- If the small siren's label turns out to say 12 V or 24 V DC, feed it from
  a matching DC PSU on the ZBMINIR2's output instead; the roof siren stays
  on 220 V.

Test: Developer Tools → Actions → `switch.turn_on` on `switch.siren`
sounds the siren; `switch.turn_off` silences it. Repeat with the grid
switched off at the main to prove it runs from the inverter.
