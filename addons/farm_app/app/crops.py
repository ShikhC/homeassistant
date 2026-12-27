"""Crop fertigation schedule presets (Moradabad open-field watermelon), CSV import/export, and due-cycle advisor."""
from __future__ import annotations

import csv
import datetime as dt
import io
from typing import Any

MORADABAD_WATERMELON_NAME = "Watermelon — Open Field (Moradabad Zaid)"
MORADABAD_WATERMELON_DESC = (
    "75–80 day open-field drip fertigation schedule for Western UP / Moradabad loam soil "
    "(Feb–May Zaid season). Doses are per whole zone (0.393 ha / ~1 acre) and auto-scale "
    "to 0.5x when assigned to an individual 0.2 ha subzone (a or b)."
)

# (stage_name, day_from, day_to, every_n_days, fertiliser_type, dose_per_zone, unit, water_litres, notes)
MORADABAD_WATERMELON_STEPS: list[tuple[str, int, int, int, str, float, str, float, str]] = [
    ("Establishment & Rooting", 1, 15, 4, "MAP 12-61-0", 1.8, "kg", 1500.0, "High phosphorus for fast root initiation after sowing/transplanting"),
    ("Establishment & Rooting", 5, 15, 5, "NPK 19-19-19", 1.5, "kg", 1500.0, "Balanced starter nutrition for early leaf growth"),
    ("Vine Growth (Vegetative)", 16, 35, 4, "NPK 19-19-19", 3.0, "kg", 2500.0, "Vigorous runner & canopy expansion"),
    ("Vine Growth (Vegetative)", 18, 34, 6, "Urea", 2.0, "kg", 2500.0, "Nitrogen boost during active vine spread"),
    ("Vine Growth (Vegetative)", 20, 35, 10, "Micronutrients", 0.5, "L", 2000.0, "Chelated Zn/Fe/B/Mn mix before flowering"),
    ("Flowering & Fruit Set", 36, 50, 4, "Calcium Nitrate", 3.5, "kg", 3000.0, "Critical Ca + fast N to prevent blossom-end rot (do NOT mix with MAP)"),
    ("Flowering & Fruit Set", 38, 50, 5, "MAP 12-61-0", 2.0, "kg", 2500.0, "Flower retention & strong fruit set (run on alternate day from Calcium Nitrate)"),
    ("Fruit Sizing & Sweetness", 51, 70, 4, "SOP 0-0-50", 4.5, "kg", 3500.0, "High potash boosts Brix sweetness, deep red flesh, and fruit weight"),
    ("Fruit Sizing & Sweetness", 53, 68, 6, "Calcium Nitrate", 2.0, "kg", 3000.0, "Firm rind & crack prevention during rapid sizing"),
    ("Pre-Harvest Ripening", 71, 80, 3, "", 0.0, "kg", 1500.0, "Water only — stop fertigation & taper water for crisp, sweet melons"),
]

CSV_HEADERS = [
    "stage_name",
    "day_from",
    "day_to",
    "every_n_days",
    "fertiliser_type",
    "dose_per_zone",
    "unit",
    "water_litres",
    "notes",
]


def export_schedule_csv(steps: list[dict[str, Any]]) -> str:
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=CSV_HEADERS)
    writer.writeheader()
    for s in steps:
        writer.writerow({
            "stage_name": s.get("stage_name", ""),
            "day_from": int(s.get("day_from", 1)),
            "day_to": int(s.get("day_to", 15)),
            "every_n_days": int(s.get("every_n_days", 4)),
            "fertiliser_type": s.get("fertiliser_type", ""),
            "dose_per_zone": float(s.get("dose_per_zone", 0)),
            "unit": s.get("unit", "kg"),
            "water_litres": float(s.get("water_litres", 2000)),
            "notes": s.get("notes", ""),
        })
    return buf.getvalue()


def parse_schedule_csv(csv_text: str) -> list[dict[str, Any]]:
    text = (csv_text or "").strip().lstrip("\ufeff")
    if not text:
        raise ValueError("CSV file is empty")
    reader = csv.DictReader(io.StringIO(text))
    if not reader.fieldnames:
        raise ValueError("CSV must include a header row")

    # Normalize header keys (case/space tolerant)
    def norm(k: str) -> str:
        return k.strip().lower().replace(" ", "_").replace("-", "_")

    steps: list[dict[str, Any]] = []
    for row_idx, raw_row in enumerate(reader, start=2):
        row = {norm(k): (v or "").strip() for k, v in raw_row.items() if k}
        if not any(row.values()):
            continue
        stage = row.get("stage_name") or row.get("stage") or f"Stage {len(steps) + 1}"
        try:
            d_from = int(float(row.get("day_from") or row.get("start_day") or 1))
            d_to = int(float(row.get("day_to") or row.get("end_day") or d_from))
            every_n = max(1, int(float(row.get("every_n_days") or row.get("interval_days") or 4)))
            dose = max(0.0, float(row.get("dose_per_zone") or row.get("dose") or 0))
            water_l = max(0.0, float(row.get("water_litres") or row.get("water_l") or 2000))
        except ValueError as exc:
            raise ValueError(f"Row {row_idx}: invalid number ({exc})")
        if d_from < 1 or d_to < d_from:
            raise ValueError(f"Row {row_idx}: day_to ({d_to}) must be >= day_from ({d_from}) >= 1")

        ftype = row.get("fertiliser_type") or row.get("fertilizer_type") or row.get("nutrient") or ""
        if ftype.lower() in ("none", "water", "water only", "-"):
            ftype = ""
            dose = 0.0
        unit_raw = (row.get("unit") or "kg").strip()
        unit = "L" if unit_raw.upper() == "L" else "kg"
        notes = row.get("notes") or ""
        steps.append({
            "stage_name": stage,
            "day_from": d_from,
            "day_to": d_to,
            "every_n_days": every_n,
            "fertiliser_type": ftype,
            "dose_per_zone": round(dose, 2),
            "unit": unit,
            "water_litres": round(water_l, 1),
            "notes": notes,
        })

    if not steps:
        raise ValueError("No valid schedule rows found in CSV")
    return steps


def compute_crop_suggestions(
    *,
    plantings: list[dict[str, Any]],
    schedules_by_id: dict[int, dict[str, Any]],
    recent_fert_logs: list[dict[str, Any]],
    today: dt.date | None = None,
) -> dict[str, Any]:
    """Compute current stage and next upcoming fertigation cycle for every planted zone/subzone.

    Also groups due/upcoming items by single fertiliser_type so the Caretaker can load
    a complete single-nutrient run into the Control Run Builder in 1 tap.
    """
    ref_day = today or dt.datetime.now(dt.timezone.utc).date()

    # Index last applied date per (zone_or_subzone_tag, fertiliser_type_lower).
    # Whole-zone logs ("4") cover "4", "4a", and "4b"; subzone logs ("4a") ONLY cover "4a".
    last_applied: dict[tuple[str, str], dt.date] = {}
    for rec in recent_fert_logs:
        ft_key = str(rec.get("fertiliser_type") or "").strip().lower()
        ts_day_s = str(rec.get("ts") or "")[:10]
        try:
            rec_day = dt.date.fromisoformat(ts_day_s)
        except ValueError:
            continue
        tags = rec.get("subzones") or [str(z) for z in (rec.get("zones") or [])]
        for raw_tag in tags:
            tag = str(raw_tag).strip().lower()
            if not tag:
                continue
            covered = [tag, f"{tag}a", f"{tag}b"] if tag.isdigit() else [tag]
            for ck in covered:
                k = (ck, ft_key)
                if k not in last_applied or rec_day > last_applied[k]:
                    last_applied[k] = rec_day

    items: list[dict[str, Any]] = []
    planting_summaries: list[dict[str, Any]] = []

    for p in plantings:
        sched = schedules_by_id.get(int(p["schedule_id"]))
        if not sched or not sched.get("steps"):
            continue
        try:
            sow = dt.date.fromisoformat(str(p["sow_date"])[:10])
        except ValueError:
            continue

        zone = int(p["zone"])
        subzone = str(p.get("subzone") or "both").lower()
        area_factor = 0.5 if subzone in ("a", "b") else 1.0
        das = (ref_day - sow).days + 1
        max_day = max(int(s["day_to"]) for s in sched["steps"])

        # Find current active steps (or first upcoming step if before sowing)
        active_steps = [s for s in sched["steps"] if int(s["day_from"]) <= das <= int(s["day_to"])]
        current_stage = active_steps[0]["stage_name"] if active_steps else (
            "Pre-Sowing" if das < 1 else "Harvest / Complete"
        )

        planting_summaries.append({
            "id": p["id"],
            "zone": zone,
            "subzone": subzone,
            "area_ha": round(0.393 * area_factor, 3),
            "schedule_id": sched["id"],
            "crop_name": sched["name"],
            "variety": p.get("variety") or "",
            "sow_date": sow.isoformat(),
            "das": das,
            "total_days": max_day,
            "current_stage": current_stage,
            "notes": p.get("notes") or "",
        })

        candidate_steps = active_steps
        if not candidate_steps and das < 1:
            first_day = min(int(s["day_from"]) for s in sched["steps"])
            candidate_steps = [s for s in sched["steps"] if int(s["day_from"]) == first_day]

        for step in candidate_steps:
            ftype = str(step.get("fertiliser_type") or "").strip()
            every_n = max(1, int(step.get("every_n_days") or 4))
            dose_scaled = round(float(step.get("dose_per_zone") or 0.0) * area_factor, 2)
            water_scaled = round(float(step.get("water_litres") or 2000.0) * area_factor, 0)
            unit = "L" if str(step.get("unit") or "kg").upper() == "L" else "kg"

            if das < 1:
                due_date = sow + dt.timedelta(days=int(step["day_from"]) - 1)
                due_in_days = (due_date - ref_day).days
                due_status = "upcoming"
                last_date_s = None
            else:
                z_lookup = f"{zone}{'' if subzone == 'both' else subzone}"
                last_d = last_applied.get((z_lookup, ftype.lower())) if ftype else None
                last_date_s = last_d.isoformat() if last_d else None
                stage_start_date = sow + dt.timedelta(days=int(step["day_from"]) - 1)
                if last_d and last_d >= stage_start_date:
                    due_date = last_d + dt.timedelta(days=every_n)
                    due_in_days = (due_date - ref_day).days
                else:
                    # Not yet applied during this stage
                    days_into_stage = max(0, das - int(step["day_from"]))
                    if days_into_stage == 0:
                        due_date = ref_day
                        due_in_days = 0
                    else:
                        due_date = stage_start_date
                        due_in_days = -days_into_stage

                if due_in_days < 0:
                    due_status = "overdue"
                elif due_in_days == 0:
                    due_status = "due_today"
                else:
                    due_status = "upcoming"

            items.append({
                "zone": zone,
                "subzone": subzone,
                "zone_tag": f"Z{zone}{'' if subzone == 'both' else subzone}",
                "crop_name": sched["name"],
                "variety": p.get("variety") or "",
                "sow_date": sow.isoformat(),
                "das": das,
                "stage_name": step["stage_name"],
                "fertiliser_type": ftype,
                "dose": dose_scaled,
                "unit": unit,
                "water_litres": water_scaled,
                "every_n_days": every_n,
                "due_date": due_date.isoformat(),
                "due_in_days": due_in_days,
                "status": due_status,
                "last_applied": last_date_s,
                "notes": step.get("notes") or "",
            })

    # Sort: overdue first, then due_today, then soonest upcoming
    items.sort(key=lambda x: (x["due_in_days"], x["zone"], x["subzone"], x["fertiliser_type"]))

    # Group single-nutrient ready-to-load batches (due within next 2 days)
    grouped: dict[str, dict[str, Any]] = {}
    for it in items:
        if it["due_in_days"] > 2:
            continue
        key = it["fertiliser_type"] or "__water_only__"
        if key not in grouped:
            grouped[key] = {
                "fertiliser_type": it["fertiliser_type"],
                "unit": it["unit"],
                "status": it["status"],
                "earliest_due_in_days": it["due_in_days"],
                "total_dose": 0.0,
                "total_water_litres": 0.0,
                "zones": [],
            }
        g = grouped[key]
        # Avoid adding duplicate (zone, subzone) in the same single-nutrient batch
        if not any(z["zone"] == it["zone"] and z["subzone"] == it["subzone"] for z in g["zones"]):
            g["zones"].append(it)
            g["total_dose"] = round(g["total_dose"] + float(it["dose"]), 2)
            g["total_water_litres"] = round(g["total_water_litres"] + float(it["water_litres"]), 0)
            if it["due_in_days"] < g["earliest_due_in_days"]:
                g["earliest_due_in_days"] = it["due_in_days"]
                g["status"] = it["status"]

    grouped_list = sorted(grouped.values(), key=lambda g: (g["earliest_due_in_days"], g["fertiliser_type"]))

    return {
        "today": ref_day.isoformat(),
        "plantings": planting_summaries,
        "items": items,
        "recommended_runs": grouped_list,
    }
