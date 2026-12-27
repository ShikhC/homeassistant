# Quote Requirement — Electrical & Network Wholesaler (Moradabad)

**Buyer / Site:** Shikhar Choudhary — Fatehpur Bisnoi, Moradabad (UP)
**Reference Layout:** `docs/trench-electric-lan-layout.svg` (`6 × 20 ft` poles + `4` drip trenches + pump-room control panel + starters)
**Preferred Brands:**
- **Power & Control Cables:** Polycab / Finolex / Havells (100% pure copper, ISI marked)
- **Outdoor Cat6 LAN:** D-Link / Finolex / Polycab / Digisol / CommScope (**STRICTLY 100% Pure Solid Bare Copper `23 AWG` — NO CCA!**)
- **Switchgear & Protection:** Schneider / ABB / Legrand / L&T / Minilec / GIC

---

## 1. Underground Trench & 20 ft Pole Power Cables (230 V AC)

| Sl. | Item Description | Exact Specification | Qty | Unit | Notes / Route |
|---:|---|---|---:|---|---|
| 1 | **3-Core × `2.5 mm²` Copper Cable** *(quote both FRLS Round Flexible & Armoured XLPE)* | Polycab / Finolex / Havells, `1100 V` grade, L+N+Earth | **250** | m | Road backbone (`House→Gate 72 m`, `House→Z4/Z6 116 m`) + `House↔Pump Room 20 m` + slack |
| 2 | **3-Core × `1.5 mm²` Copper Cable** (FRLS Round Flexible) | Polycab / Finolex / Havells, `1100 V` grade, L+N+Earth | **500** | m | `5 × 100 m` coils — 4 drip trench branches (`383 m`) + `6 × 20 ft` pole risers + box slack |

---

## 2. Pump-Room Valve & Instrument Cables (Low-Voltage)

| Sl. | Item Description | Exact Specification | Qty | Unit | Notes / Purpose |
|---:|---|---|---:|---|---|
| 1 | **`16-Core × 1.5 mm²` Copper Flexible Cable** *(if unavailable, quote `2 × 8-Core × 1.5 mm²`)* | Polycab / Finolex multi-core flexible copper | **20** | m | Control panel → valve manifold (`13` zone/subzone valves + `1` fertigation + common + spares) |
| 2 | **`2-Core × 0.75 mm²` Shielded / Screened Instrument Cable** | Polycab / Lapp `LiYCY` class, annealed tinned/bare copper with foil/braid shield | **25** | m | Pressure transmitters (`P1`, `P2`) & reed-pulse water meter (blocks 7.5 hp motor EMI) |

---

## 3. Outdoor Underground Cat6 LAN Cable & Accessories

| Sl. | Item Description | Exact Specification | Qty | Unit | Notes |
|---:|---|---|---:|---|---|
| 1 | **Outdoor Cat6 Gel-Filled / Double-Jacket UV PE Cable** | **100% Pure Solid Bare Copper, `23 AWG`** (D-Link / Finolex / Polycab / Digisol) — **NO CCA** | **1 box (Phase 1) or 3 boxes (All 6 Poles)** *(305 m/box)* | **1 box (`305 m`)** covers Pump Room (`2×15 m`), Gate `P1` (`82 m`) & Turning Area `P4` (`115 m`); pull `P2, P3, P5, P6` later via pull ropes. Buy **3 boxes (`915 m`)** only if cabling all 6 field poles on Day 1 |
| 2 | Outdoor Shielded Cat6 RJ45 Modular Plugs + Boots | Pass-through or standard Cat6 `23 AWG` | **30** | pcs | Terminations at house switch & pole boxes |
| 3 | **16-Port PoE+ Switch with `250–300 m` Extend Mode** *(quote both)* | **Pick 1 (All-Gigabit + 250 W):** `TP-Link TL-SG1218MP` (`16× 1G PoE+`, `2× 1G RJ45`, `250 m` Extend)<br>**Pick 2 (CCTV-focused + 300 m / 6 kV surge):** `Hikvision DS-3E0318P-E/M` (`16× 100M PoE+`, `1× 1G`, `300 m` Extend) | **1** | pc | Handles 6 farmhouse cameras + up to 6 field poles (`115–224 m` via Extend Mode) + Pump Room + M2 Gateway *(note: `SG` = Gigabit; `SL`/`0318` = 100 Mbps)* |
| 4 | *(Optional — if >3 indoor wall points)* **8-Port Gigabit Non-PoE Switch** | `TP-Link TL-SG108` (metal, 1000 Mbps) | **1** | pc | Clean Gigabit ports for TV, Desk, extra wall points & HA PC so all 16 PoE ports stay dedicated to cameras & farm devices |

---

## 4. Waterproof Pole Boxes, Cable Glands, Splices & Trench Safety

| Sl. | Item Description | Exact Specification | Qty | Unit | Purpose |
|---:|---|---|---:|---|---|
| 1 | **IP65/IP66 Outdoor Weatherproof Junction Box** | `200 × 150 × 100 mm`, UV-stabilized ABS/Polycarbonate with rubber gasket (Hensel / Schneider / Sintex / Trinity) | **7** | pcs | `6` for the 20 ft poles + `1` for the pump-room valve manifold |
| 2 | **IP68 Waterproof Cable Glands** (`PG13.5 / M20`) | Nylon or nickel-plated brass with locknut & rubber seal | **30** | pcs | Bottom-entry power & valve-cable entries |
| 3 | **IP68 Waterproof Cable Glands** (`PG9 / M16`) | Nylon or brass with rubber seal | **15** | pcs | Bottom-entry Cat6 & sensor-cable entries |
| 4 | **IP68 Waterproof Gel-Filled Wire Connectors** | WAGO 221 Gelbox / 3M Scotchlok / IP68 3-way inline splice kits | **25** | pcs | `13` at solenoid valve leads + `12` for draw-pit/pole AC splices (no plain tape!) |
| 5 | **Underground Electric Warning Tape** | `"DANGER / CAUTION ELECTRIC CABLE"`, 150 mm wide (`300 m` rolls) | **2** | rolls *(600 m)* | Laid 200–300 mm above buried conduits |
| 6 | **Nylon Pull Rope (`4–6 mm`)** | Braided polypropylene/nylon | **1,300** | m | Left inside all buried conduits for cable pulling |

---

## 5. Protection, Earthing, Pump Starters & Roof Siren

| Sl. | Item Description | Exact Specification | Qty | Unit | Check / Notes |
|---:|---|---|---:|---|---|
| 1 | **16 A, 30 mA 2-Pole RCBO** | Schneider / ABB / Legrand / L&T (Type A or AC, 6 kA) | **2** | pcs | 1 for House DB field-light circuit + 1 for Pump-room control panel incomer |
| 2 | **Type-2 AC Surge Protection Device (SPD)** | `230 V` 1P+N, DIN rail (`20–40 kA`, Schneider / Havells / OBO) | **1** | pc | Protects Waveshare controller & 24 V PSUs inside pump-room panel |
| 3 | **3-Phase Phase-Failure Relay (PFR / SPP)** | 415 V 3-phase (phase loss, sequence, under-voltage), **2 volt-free C/O contacts** (Minilec / GIC / Selec) | **1** | pc | **Check first:** skip if existing 7.5 hp starter already has SPP with a spare contact (+1 if 2 hp is 3-phase) |
| 4 | **MANUAL–OFF–AUTO 3-Position Rotary Selector** | `10–16 A` (L&T / Salzer / Kaycee) **with spare auxiliary contact block** | **2** | sets | One per pump starter (`7.5 hp` + `2 hp`) |
| 5 | **Latching Mushroom-Head E-STOP Button** | Twist-to-release, **`1 NC + 1 NO`** auxiliary contacts | **2** | pcs | Hard emergency kill on both pump starters |
| 6 | **Pump-Room Earthing Kit** | `2–3 m` Copper-bonded rod (`14–17 mm`) + `25 kg` chemical backfill + `15 m` of `6–10 mm²` green copper wire + brass clamp | **1** | set | Dedicated earth pit for pump-room AC SPD, Ethernet surge protector & starters |
| 7 | **Roof Outdoor Siren + Circuit** | `230 V` loud outdoor electronic/motor hooter + `1 × 6 A SP MCB` + `25 m` `2C × 1.5 mm²` wire | **1** | set | Wired to house inverter DB |
| 8 | *(Confirm starter brand first)* **Contactor `K1` & Overload `OL` Aux Blocks** + **230 V Interposing Relay** | Matching L&T/BCH/Siemens starter (`1 NO` on K1, `1 NO` trip on OL); 230 V DIN relay only if starter coil is 415 V | **2 sets** | — | Electrician confirms starter brand & coil voltage on site first |

---

## 6. Quote Checklist (Ask Wholesaler to Confirm)
1. **Item-wise net rate + GST %** (`18%`) and **exact brand / model** for every cable & breaker.
2. **Written confirmation on Cat6:** `100% Pure Solid Bare Copper 23 AWG` (reject CCA / aluminum-core cable).
3. **Stock availability & delivery** to Fatehpur Bisnoi, Moradabad.

---

## 7. Ready-to-Send WhatsApp Message

> Namaste ji, Fatehpur Bisnoi (Moradabad) farm par underground power, camera LAN aur pump-room automation ke liye neeche diye gaye items ka apna best wholesale rate + brand + GST bhej dijiye:
>
> **1. Power & Control Cables (Polycab / Finolex / Havells — 100% Copper):**
> - 3-Core × 2.5 sq.mm Copper (FRLS round flexible AUR Armoured XLPE dono ka rate): **250 meter**
> - 3-Core × 1.5 sq.mm Copper (FRLS round flexible): **500 meter** (5 × 100 m coils)
> - 16-Core × 1.5 sq.mm Copper flexible (ya 2 × 8-Core × 1.5 sq.mm): **20 meter**
> - 2-Core × 0.75 sq.mm Shielded / Screened instrument cable (Lapp/Polycab): **25 meter**
>
> **2. Outdoor Cat6 LAN (STRICTLY 100% Pure Solid Copper 23 AWG — CCA nahi chahiye):**
> - Outdoor Double-Jacket UV / Gel-Filled Cat6 (D-Link / Finolex / Polycab): **1 box (305 m) aur 3 boxes dono ka per-box rate**
> - Cat6 RJ45 connectors (23 AWG): **30 pcs**
> - 16-Port PoE+ Switch (250–300 m Extend mode): **TP-Link TL-SG1218MP** (Gigabit, 250W) AUR **Hikvision DS-3E0318P-E/M** (300m, 6kV surge) — dono ka rate (1 pc)
> - Optional: TP-Link TL-SG108 (8-port Gigabit metal switch): **1 pc**
>
> **3. Waterproof Pole Boxes, Glands & Trench Safety:**
> - IP65/IP66 Outdoor Weatherproof ABS Junction Box (200×150×100 mm, gasket wala): **7 pcs**
> - IP68 Cable Glands: PG13.5/M20 (**30 pcs**) + PG9/M16 (**15 pcs**)
> - IP68 Waterproof Gel-Filled Wire Connectors / 3-way inline waterproof joints: **25 pcs**
> - Underground Electric Warning Tape: **600 m** (2 rolls) + 4–6 mm Nylon Pull Rope: **1,300 m**
>
> **4. Protection, Earthing & Pump Starter Parts (Schneider / ABB / Legrand / L&T / Minilec):**
> - 16 A, 30 mA 2-Pole RCBO: **2 pcs**
> - Type-2 AC Surge Protector (SPD) 230 V 1P+N: **1 pc**
> - 3-Phase Phase-Failure Relay (SPP/PFR) with 2 changeover contacts (Minilec/GIC/Selec): **1 pc**
> - 3-Position MANUAL–OFF–AUTO Selector (10–16 A) with spare aux block: **2 sets**
> - Latching Mushroom E-STOP button (1 NC + 1 NO): **2 pcs**
> - Copper-bonded Earthing Rod (2–3 m) + chemical backfill + 15 m 6/10 sq.mm green earth wire: **1 set**
> - 230 V Outdoor Roof Hooter/Siren + 6 A MCB + 25 m 2C×1.5 mm² wire: **1 set**
>
> Kripya item-wise rate aur delivery time bhej dijiye. Dhanyawad!
