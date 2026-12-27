"""SQLite storage for users/roles, zone config, fertiliser catalog, live runs, water/fertigation/soil ledgers, and audit log."""
from __future__ import annotations

import datetime as dt
import json
import pathlib
import sqlite3
import threading
from typing import Any

from .crops import (
    MORADABAD_WATERMELON_DESC,
    MORADABAD_WATERMELON_NAME,
    MORADABAD_WATERMELON_STEPS,
    compute_crop_suggestions,
)

ROLES = ("admin", "controller", "caretaker", "viewer")
ALL_ZONES = [1, 2, 3, 4, 5, 6]

DEFAULT_FERTILISERS = [
    ("NPK 19-19-19", "Balanced vegetative growth", "kg"),
    ("MAP 12-61-0", "Rooting & flowering (high phosphorus)", "kg"),
    ("SOP 0-0-50", "Fruiting & quality (potash)", "kg"),
    ("Calcium Nitrate", "Calcium & fast nitrogen", "kg"),
    ("Urea", "Nitrogen boost", "kg"),
    ("Micronutrients", "Chelated trace mix (Zn/Fe/B/Mn)", "L"),
    ("Custom", "Specify fertiliser details in notes", "kg"),
]

DEFAULT_APP_SETTINGS = {
    "s2108_override_hours": "48",
    "weather_entity": "",
    "weather_preview": "",
}


def utcnow_iso() -> str:
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")


def parse_iso(ts: str | None) -> dt.datetime | None:
    if not ts:
        return None
    try:
        d = dt.datetime.fromisoformat(ts.replace("Z", "+00:00"))
        if d.tzinfo is None:
            d = d.replace(tzinfo=dt.timezone.utc)
        return d
    except ValueError:
        return None


class FarmDB:
    def __init__(self, path: pathlib.Path) -> None:
        self.path = path
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self._conn = sqlite3.connect(str(self.path), check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._conn.execute("PRAGMA journal_mode=WAL;")
        self._conn.execute("PRAGMA foreign_keys=ON;")
        self._init_schema()

    def close(self) -> None:
        with self._lock:
            self._conn.close()

    def _init_schema(self) -> None:
        with self._lock, self._conn:
            self._conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS users (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    username TEXT NOT NULL UNIQUE COLLATE NOCASE,
                    display_name TEXT NOT NULL,
                    role TEXT NOT NULL CHECK(role IN ('admin','controller','caretaker','viewer')),
                    allowed_zones TEXT NOT NULL DEFAULT '[1,2,3,4,5,6]',
                    password_hash TEXT NOT NULL,
                    active INTEGER NOT NULL DEFAULT 1,
                    must_change_password INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS fertiliser_types (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL UNIQUE COLLATE NOCASE,
                    description TEXT NOT NULL DEFAULT '',
                    default_unit TEXT NOT NULL DEFAULT 'kg',
                    active INTEGER NOT NULL DEFAULT 1,
                    sort_order INTEGER NOT NULL DEFAULT 100
                );

                CREATE TABLE IF NOT EXISTS zone_config (
                    zone INTEGER PRIMARY KEY CHECK(zone BETWEEN 1 AND 6),
                    label TEXT NOT NULL,
                    crop TEXT NOT NULL DEFAULT 'Vegetables',
                    area_ha REAL NOT NULL DEFAULT 0.393,
                    soil_sensor_entity TEXT NOT NULL DEFAULT '',
                    dry_pct REAL NOT NULL DEFAULT 22.0,
                    wet_pct REAL NOT NULL DEFAULT 50.0
                );

                CREATE TABLE IF NOT EXISTS app_settings (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS irrigation_runs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    started_at TEXT NOT NULL,
                    ended_at TEXT,
                    mode TEXT NOT NULL DEFAULT 'litres' CHECK(mode IN ('litres','time')),
                    has_fertigation INTEGER NOT NULL DEFAULT 0,
                    fertiliser_type TEXT NOT NULL DEFAULT '',
                    fert_unit TEXT NOT NULL DEFAULT 'kg',
                    triggered_by TEXT NOT NULL,
                    source TEXT NOT NULL DEFAULT 'app',
                    status TEXT NOT NULL DEFAULT 'running',
                    fertigation_log_id INTEGER,
                    notes TEXT NOT NULL DEFAULT ''
                );
                CREATE INDEX IF NOT EXISTS idx_runs_status ON irrigation_runs(status);

                CREATE TABLE IF NOT EXISTS run_zone_items (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    run_id INTEGER NOT NULL REFERENCES irrigation_runs(id) ON DELETE CASCADE,
                    zone INTEGER NOT NULL CHECK(zone BETWEEN 1 AND 6),
                    subzone TEXT NOT NULL DEFAULT 'both',
                    seq_order INTEGER NOT NULL DEFAULT 0,
                    water_mode TEXT NOT NULL DEFAULT 'litres',
                    water_target_l REAL NOT NULL DEFAULT 0,
                    water_done_l REAL NOT NULL DEFAULT 0,
                    time_target_min REAL NOT NULL DEFAULT 0,
                    time_done_min REAL NOT NULL DEFAULT 0,
                    fert_target REAL NOT NULL DEFAULT 0,
                    fert_done REAL NOT NULL DEFAULT 0,
                    fert_unit TEXT NOT NULL DEFAULT 'kg',
                    status TEXT NOT NULL DEFAULT 'queued',
                    started_at TEXT,
                    ended_at TEXT
                );
                CREATE INDEX IF NOT EXISTS idx_run_zones_run ON run_zone_items(run_id, seq_order);

                CREATE TABLE IF NOT EXISTS water_log (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    ts TEXT NOT NULL,
                    zone INTEGER NOT NULL CHECK(zone BETWEEN 1 AND 6),
                    litres REAL NOT NULL CHECK(litres >= 0),
                    source TEXT NOT NULL DEFAULT 'meter'
                );
                CREATE INDEX IF NOT EXISTS idx_water_ts_zone ON water_log(ts, zone);

                CREATE TABLE IF NOT EXISTS fertigation_log (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    ts TEXT NOT NULL,
                    zones TEXT NOT NULL,
                    subzones TEXT NOT NULL DEFAULT '[]',
                    fertiliser_type TEXT NOT NULL,
                    target_kg REAL NOT NULL,
                    actual_kg REAL,
                    unit TEXT NOT NULL DEFAULT 'kg',
                    water_litres REAL NOT NULL DEFAULT 0,
                    triggered_by TEXT NOT NULL,
                    source TEXT NOT NULL DEFAULT 'app',
                    status TEXT NOT NULL DEFAULT 'started',
                    notes TEXT NOT NULL DEFAULT ''
                );
                CREATE INDEX IF NOT EXISTS idx_fert_ts ON fertigation_log(ts);

                CREATE TABLE IF NOT EXISTS soil_log (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    ts TEXT NOT NULL,
                    zone INTEGER NOT NULL CHECK(zone BETWEEN 0 AND 6),
                    source TEXT NOT NULL,
                    moisture_pct REAL,
                    temp_c REAL,
                    ec_ds_m REAL,
                    pore_ec_ds_m REAL,
                    logged_by TEXT NOT NULL DEFAULT 'system'
                );
                CREATE INDEX IF NOT EXISTS idx_soil_ts_zone ON soil_log(ts, zone);

                CREATE TABLE IF NOT EXISTS audit_log (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    ts TEXT NOT NULL,
                    username TEXT NOT NULL,
                    role TEXT NOT NULL,
                    action TEXT NOT NULL,
                    details TEXT NOT NULL DEFAULT ''
                );
                CREATE INDEX IF NOT EXISTS idx_audit_ts ON audit_log(ts);

                CREATE TABLE IF NOT EXISTS crop_schedules (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL UNIQUE COLLATE NOCASE,
                    description TEXT NOT NULL DEFAULT '',
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS crop_schedule_steps (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    schedule_id INTEGER NOT NULL REFERENCES crop_schedules(id) ON DELETE CASCADE,
                    stage_name TEXT NOT NULL,
                    day_from INTEGER NOT NULL,
                    day_to INTEGER NOT NULL,
                    every_n_days INTEGER NOT NULL DEFAULT 4,
                    fertiliser_type TEXT NOT NULL DEFAULT '',
                    dose_per_zone REAL NOT NULL DEFAULT 0,
                    unit TEXT NOT NULL DEFAULT 'kg',
                    water_litres REAL NOT NULL DEFAULT 2000,
                    notes TEXT NOT NULL DEFAULT '',
                    sort_order INTEGER NOT NULL DEFAULT 0
                );
                CREATE INDEX IF NOT EXISTS idx_crop_steps_sched ON crop_schedule_steps(schedule_id, day_from);

                CREATE TABLE IF NOT EXISTS zone_plantings (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    zone INTEGER NOT NULL CHECK(zone BETWEEN 1 AND 6),
                    subzone TEXT NOT NULL DEFAULT 'both' CHECK(subzone IN ('both','a','b')),
                    schedule_id INTEGER NOT NULL REFERENCES crop_schedules(id) ON DELETE CASCADE,
                    sow_date TEXT NOT NULL,
                    variety TEXT NOT NULL DEFAULT '',
                    notes TEXT NOT NULL DEFAULT '',
                    active INTEGER NOT NULL DEFAULT 1,
                    created_at TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_plantings_zone ON zone_plantings(zone, subzone, active);
                """
            )

            # Idempotent column migrations for existing databases
            ft_cols = {r["name"] for r in self._conn.execute("PRAGMA table_info(fertiliser_types)").fetchall()}
            if "default_unit" not in ft_cols:
                self._conn.execute("ALTER TABLE fertiliser_types ADD COLUMN default_unit TEXT NOT NULL DEFAULT 'kg'")

            fl_cols = {r["name"] for r in self._conn.execute("PRAGMA table_info(fertigation_log)").fetchall()}
            if "unit" not in fl_cols:
                self._conn.execute("ALTER TABLE fertigation_log ADD COLUMN unit TEXT NOT NULL DEFAULT 'kg'")
            if "subzones" not in fl_cols:
                self._conn.execute("ALTER TABLE fertigation_log ADD COLUMN subzones TEXT NOT NULL DEFAULT '[]'")

            rz_cols = {r["name"] for r in self._conn.execute("PRAGMA table_info(run_zone_items)").fetchall()}
            if "water_mode" not in rz_cols:
                self._conn.execute("ALTER TABLE run_zone_items ADD COLUMN water_mode TEXT NOT NULL DEFAULT 'litres'")
            if "subzone" not in rz_cols:
                self._conn.execute("ALTER TABLE run_zone_items ADD COLUMN subzone TEXT NOT NULL DEFAULT 'both'")

            zc_cols = {r["name"] for r in self._conn.execute("PRAGMA table_info(zone_config)").fetchall()}
            if "crop_a" not in zc_cols:
                self._conn.execute("ALTER TABLE zone_config ADD COLUMN crop_a TEXT NOT NULL DEFAULT ''")
                self._conn.execute("UPDATE zone_config SET crop_a = crop WHERE crop_a = ''")
            if "crop_b" not in zc_cols:
                self._conn.execute("ALTER TABLE zone_config ADD COLUMN crop_b TEXT NOT NULL DEFAULT ''")
                self._conn.execute("UPDATE zone_config SET crop_b = crop WHERE crop_b = ''")

            # Seed default fertilisers
            if self._conn.execute("SELECT COUNT(*) FROM fertiliser_types").fetchone()[0] == 0:
                for idx, (name, desc, unit) in enumerate(DEFAULT_FERTILISERS, start=1):
                    self._conn.execute(
                        "INSERT INTO fertiliser_types(name, description, default_unit, active, sort_order) VALUES (?,?,?,1,?)",
                        (name, desc, unit, idx * 10),
                    )

            # Seed default zone configs (Z1..Z6 matching docs/land-layout.svg)
            for z in ALL_ZONES:
                self._conn.execute(
                    """
                    INSERT OR IGNORE INTO zone_config(zone, label, crop, crop_a, crop_b, area_ha, soil_sensor_entity, dry_pct, wet_pct)
                    VALUES (?, ?, 'Vegetables', 'Vegetables', 'Vegetables', 0.393, '', 22.0, 50.0)
                    """,
                    (z, f"Zone {z}"),
                )

            # Seed default app settings
            for k, v in DEFAULT_APP_SETTINGS.items():
                self._conn.execute("INSERT OR IGNORE INTO app_settings(key, value) VALUES (?, ?)", (k, v))

            # Seed Moradabad Open-Field Watermelon crop fertigation schedule
            if self._conn.execute("SELECT COUNT(*) FROM crop_schedules").fetchone()[0] == 0:
                cur = self._conn.execute(
                    "INSERT INTO crop_schedules(name, description, created_at) VALUES (?,?,?)",
                    (MORADABAD_WATERMELON_NAME, MORADABAD_WATERMELON_DESC, utcnow_iso()),
                )
                sid = int(cur.lastrowid)
                for idx, st in enumerate(MORADABAD_WATERMELON_STEPS):
                    self._conn.execute(
                        """
                        INSERT INTO crop_schedule_steps(
                            schedule_id, stage_name, day_from, day_to, every_n_days,
                            fertiliser_type, dose_per_zone, unit, water_litres, notes, sort_order
                        ) VALUES (?,?,?,?,?,?,?,?,?,?,?)
                        """,
                        (sid, *st, idx * 10),
                    )

    # ---------- App Settings ----------

    def get_settings(self) -> dict[str, str]:
        with self._lock:
            rows = self._conn.execute("SELECT key, value FROM app_settings").fetchall()
            out = dict(DEFAULT_APP_SETTINGS)
            for r in rows:
                out[r["key"]] = r["value"]
            return out

    def get_setting(self, key: str, default: str = "") -> str:
        with self._lock:
            row = self._conn.execute("SELECT value FROM app_settings WHERE key=?", (key,)).fetchone()
            return row["value"] if row else DEFAULT_APP_SETTINGS.get(key, default)

    def set_setting(self, key: str, value: str) -> None:
        with self._lock, self._conn:
            self._conn.execute(
                "INSERT INTO app_settings(key, value) VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                (key, str(value)),
            )

    # ---------- Zone Config ----------

    def get_zone_configs(self, allowed_zones: list[int] | None = None) -> dict[str, dict[str, Any]]:
        allowed = set(allowed_zones) if allowed_zones is not None else set(ALL_ZONES)
        with self._lock:
            rows = self._conn.execute("SELECT * FROM zone_config ORDER BY zone").fetchall()
            out: dict[str, dict[str, Any]] = {}
            for r in rows:
                if int(r["zone"]) in allowed:
                    out[str(r["zone"])] = dict(r)
            return out

    @staticmethod
    def _compose_zone_crop(crop_a: str, crop_b: str) -> str:
        a = (crop_a or "").strip()
        b = (crop_b or "").strip()
        if not a and not b:
            return "Unplanted"
        if a.lower() == b.lower():
            return a[:60]
        if a and b:
            return f"a: {a} · b: {b}"[:80]
        if a:
            return f"a: {a} · b: —"[:80]
        return f"a: — · b: {b}"[:80]

    def update_zone_config(
        self,
        zone: int,
        *,
        label: str | None = None,
        crop: str | None = None,
        crop_a: str | None = None,
        crop_b: str | None = None,
        soil_sensor_entity: str | None = None,
        dry_pct: float | None = None,
        wet_pct: float | None = None,
    ) -> dict[str, Any] | None:
        if not (1 <= zone <= 6):
            return None
        with self._lock, self._conn:
            row = self._conn.execute("SELECT * FROM zone_config WHERE zone=?", (zone,)).fetchone()
            if not row:
                return None
            cur_a = row["crop_a"] if "crop_a" in row.keys() else row["crop"]
            cur_b = row["crop_b"] if "crop_b" in row.keys() else row["crop"]
            if crop_a is not None or crop_b is not None:
                new_a = crop_a.strip()[:60] if crop_a is not None else cur_a
                new_b = crop_b.strip()[:60] if crop_b is not None else cur_b
                new_crop = self._compose_zone_crop(new_a, new_b)
            elif crop is not None:
                new_a = crop.strip()[:60]
                new_b = crop.strip()[:60]
                new_crop = new_a
            else:
                new_a = cur_a
                new_b = cur_b
                new_crop = row["crop"]
            self._conn.execute(
                """
                UPDATE zone_config
                SET label=?, crop=?, crop_a=?, crop_b=?, soil_sensor_entity=?, dry_pct=?, wet_pct=?
                WHERE zone=?
                """,
                (
                    label.strip() if label is not None else row["label"],
                    new_crop,
                    new_a,
                    new_b,
                    soil_sensor_entity.strip() if soil_sensor_entity is not None else row["soil_sensor_entity"],
                    float(dry_pct) if dry_pct is not None else float(row["dry_pct"]),
                    float(wet_pct) if wet_pct is not None else float(row["wet_pct"]),
                    zone,
                ),
            )
            updated = self._conn.execute("SELECT * FROM zone_config WHERE zone=?", (zone,)).fetchone()
            return dict(updated)

    # ---------- Users ----------

    def _row_to_user(self, row: sqlite3.Row | None) -> dict[str, Any] | None:
        if row is None:
            return None
        d = dict(row)
        d["allowed_zones"] = json.loads(d["allowed_zones"])
        d["active"] = bool(d["active"])
        d["must_change_password"] = bool(d["must_change_password"])
        return d

    def user_count(self) -> int:
        with self._lock:
            return int(self._conn.execute("SELECT COUNT(*) FROM users").fetchone()[0])

    def get_user_by_username(self, username: str) -> dict[str, Any] | None:
        with self._lock:
            row = self._conn.execute(
                "SELECT * FROM users WHERE username = ?", (username.strip(),)
            ).fetchone()
            return self._row_to_user(row)

    def get_user_by_id(self, user_id: int) -> dict[str, Any] | None:
        with self._lock:
            row = self._conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
            return self._row_to_user(row)

    def list_users(self) -> list[dict[str, Any]]:
        with self._lock:
            rows = self._conn.execute("SELECT * FROM users ORDER BY id").fetchall()
            out = []
            for r in rows:
                u = self._row_to_user(r)
                assert u is not None
                u.pop("password_hash", None)
                out.append(u)
            return out

    def create_user(
        self,
        username: str,
        display_name: str,
        role: str,
        password_hash: str,
        allowed_zones: list[int] | None = None,
        must_change_password: bool = False,
    ) -> dict[str, Any]:
        if role not in ROLES:
            raise ValueError(f"Invalid role: {role}")
        zones = sorted({int(z) for z in (allowed_zones or ALL_ZONES) if 1 <= int(z) <= 6})
        if role != "viewer":
            zones = list(ALL_ZONES)
        with self._lock, self._conn:
            cur = self._conn.execute(
                """
                INSERT INTO users(username, display_name, role, allowed_zones, password_hash, active, must_change_password, created_at)
                VALUES (?,?,?,?,?,1,?,?)
                """,
                (
                    username.strip().lower(),
                    display_name.strip() or username.strip(),
                    role,
                    json.dumps(zones),
                    password_hash,
                    1 if must_change_password else 0,
                    utcnow_iso(),
                ),
            )
            uid = cur.lastrowid
        user = self.get_user_by_id(int(uid))
        assert user is not None
        user.pop("password_hash", None)
        return user

    def update_user(
        self,
        user_id: int,
        *,
        display_name: str | None = None,
        role: str | None = None,
        allowed_zones: list[int] | None = None,
        active: bool | None = None,
        password_hash: str | None = None,
        must_change_password: bool | None = None,
    ) -> dict[str, Any] | None:
        existing = self.get_user_by_id(user_id)
        if not existing:
            return None
        new_role = role if role is not None else existing["role"]
        if new_role not in ROLES:
            raise ValueError(f"Invalid role: {new_role}")
        if new_role != "viewer":
            new_zones = list(ALL_ZONES)
        elif allowed_zones is not None:
            new_zones = sorted({int(z) for z in allowed_zones if 1 <= int(z) <= 6})
        else:
            new_zones = existing["allowed_zones"]

        with self._lock, self._conn:
            self._conn.execute(
                """
                UPDATE users
                SET display_name=?, role=?, allowed_zones=?, active=?, password_hash=?, must_change_password=?
                WHERE id=?
                """,
                (
                    display_name.strip() if display_name is not None else existing["display_name"],
                    new_role,
                    json.dumps(new_zones),
                    1 if (active if active is not None else existing["active"]) else 0,
                    password_hash if password_hash is not None else existing["password_hash"],
                    1 if (must_change_password if must_change_password is not None else existing["must_change_password"]) else 0,
                    user_id,
                ),
            )
        u = self.get_user_by_id(user_id)
        assert u is not None
        u.pop("password_hash", None)
        return u

    # ---------- Fertiliser Catalog ----------

    def _row_to_fert_type(self, r: sqlite3.Row) -> dict[str, Any]:
        return {
            "id": r["id"],
            "name": r["name"],
            "description": r["description"],
            "default_unit": r["default_unit"] if "default_unit" in r.keys() else "kg",
            "active": bool(r["active"]),
            "sort_order": r["sort_order"],
        }

    def list_fertilisers(self, include_inactive: bool = False) -> list[dict[str, Any]]:
        sql = "SELECT * FROM fertiliser_types"
        if not include_inactive:
            sql += " WHERE active = 1"
        sql += " ORDER BY sort_order, name"
        with self._lock:
            rows = self._conn.execute(sql).fetchall()
            return [self._row_to_fert_type(r) for r in rows]

    def add_fertiliser(self, name: str, description: str = "", default_unit: str = "kg") -> dict[str, Any]:
        unit = "L" if default_unit.upper() == "L" else "kg"
        with self._lock, self._conn:
            cur = self._conn.execute(
                "INSERT INTO fertiliser_types(name, description, default_unit, active, sort_order) VALUES (?,?,?,1,100)",
                (name.strip(), description.strip(), unit),
            )
            fid = int(cur.lastrowid)
            row = self._conn.execute("SELECT * FROM fertiliser_types WHERE id=?", (fid,)).fetchone()
            return self._row_to_fert_type(row)

    def update_fertiliser(
        self,
        fert_id: int,
        *,
        name: str | None = None,
        description: str | None = None,
        default_unit: str | None = None,
        active: bool | None = None,
    ) -> dict[str, Any] | None:
        with self._lock, self._conn:
            row = self._conn.execute("SELECT * FROM fertiliser_types WHERE id=?", (fert_id,)).fetchone()
            if not row:
                return None
            new_unit = (
                ("L" if default_unit.upper() == "L" else "kg")
                if default_unit is not None
                else row["default_unit"]
            )
            self._conn.execute(
                "UPDATE fertiliser_types SET name=?, description=?, default_unit=?, active=? WHERE id=?",
                (
                    name.strip() if name is not None else row["name"],
                    description.strip() if description is not None else row["description"],
                    new_unit,
                    1 if (active if active is not None else bool(row["active"])) else 0,
                    fert_id,
                ),
            )
            row = self._conn.execute("SELECT * FROM fertiliser_types WHERE id=?", (fert_id,)).fetchone()
            return self._row_to_fert_type(row)

    # ---------- Active & Historical Irrigation/Fertigation Runs ----------

    def create_run(
        self,
        *,
        mode: str,
        zone_items: list[dict[str, Any]],
        triggered_by: str,
        source: str = "app",
        has_fertigation: bool = False,
        fertiliser_type: str = "",
        fert_unit: str = "kg",
        fertigation_log_id: int | None = None,
        notes: str = "",
    ) -> dict[str, Any]:
        now = utcnow_iso()
        with self._lock, self._conn:
            # Close any stale running mission before starting a new one
            self._conn.execute(
                "UPDATE irrigation_runs SET status='stopped', ended_at=? WHERE status='running'",
                (now,),
            )
            cur = self._conn.execute(
                """
                INSERT INTO irrigation_runs(
                    started_at, mode, has_fertigation, fertiliser_type, fert_unit,
                    triggered_by, source, status, fertigation_log_id, notes
                ) VALUES (?,?,?,?,?,?,?,'running',?,?)
                """,
                (
                    now,
                    "time" if mode == "time" else "litres",
                    1 if has_fertigation else 0,
                    fertiliser_type.strip(),
                    "L" if fert_unit.upper() == "L" else "kg",
                    triggered_by,
                    source,
                    fertigation_log_id,
                    notes.strip(),
                ),
            )
            run_id = int(cur.lastrowid)
            for idx, item in enumerate(zone_items):
                z_status = item.get("status", "queued")
                sub = str(item.get("subzone", "both")).lower()
                if sub not in ("both", "a", "b"):
                    sub = "both"
                self._conn.execute(
                    """
                    INSERT INTO run_zone_items(
                        run_id, zone, subzone, seq_order, water_mode, water_target_l, water_done_l,
                        time_target_min, time_done_min, fert_target, fert_done,
                        fert_unit, status, started_at, ended_at
                    ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
                    """,
                    (
                        run_id,
                        int(item["zone"]),
                        sub,
                        idx,
                        "time" if str(item.get("water_mode", mode)) == "time" else "litres",
                        float(item.get("water_target_l", 0.0)),
                        float(item.get("water_done_l", 0.0)),
                        float(item.get("time_target_min", 0.0)),
                        float(item.get("time_done_min", 0.0)),
                        float(item.get("fert_target", 0.0)),
                        float(item.get("fert_done", 0.0)),
                        "L" if str(item.get("fert_unit", fert_unit)).upper() == "L" else "kg",
                        z_status,
                        item.get("started_at") or (now if z_status == "in_progress" else None),
                        item.get("ended_at") or (now if z_status == "done" else None),
                    ),
                )
        run = self.get_run_by_id(run_id)
        assert run is not None
        return run

    def get_run_by_id(self, run_id: int) -> dict[str, Any] | None:
        with self._lock:
            row = self._conn.execute("SELECT * FROM irrigation_runs WHERE id=?", (run_id,)).fetchone()
            if not row:
                return None
            zones = self._conn.execute(
                "SELECT * FROM run_zone_items WHERE run_id=? ORDER BY seq_order, zone", (run_id,)
            ).fetchall()
            out = dict(row)
            out["has_fertigation"] = bool(out["has_fertigation"])
            out["zones"] = [dict(z) for z in zones]
            return out

    def get_active_run(self) -> dict[str, Any] | None:
        with self._lock:
            row = self._conn.execute(
                "SELECT id FROM irrigation_runs WHERE status='running' ORDER BY id DESC LIMIT 1"
            ).fetchone()
            if not row:
                return None
            return self.get_run_by_id(int(row["id"]))

    def get_last_completed_run(self) -> dict[str, Any] | None:
        with self._lock:
            row = self._conn.execute(
                "SELECT id FROM irrigation_runs WHERE status IN ('completed','stopped') ORDER BY id DESC LIMIT 1"
            ).fetchone()
            if not row:
                return None
            return self.get_run_by_id(int(row["id"]))

    def update_run_zone_item(
        self,
        item_id: int,
        *,
        water_done_l: float | None = None,
        time_done_min: float | None = None,
        fert_done: float | None = None,
        status: str | None = None,
        started_at: str | None = None,
        ended_at: str | None = None,
    ) -> None:
        with self._lock, self._conn:
            row = self._conn.execute("SELECT * FROM run_zone_items WHERE id=?", (item_id,)).fetchone()
            if not row:
                return
            self._conn.execute(
                """
                UPDATE run_zone_items
                SET water_done_l=?, time_done_min=?, fert_done=?, status=?, started_at=?, ended_at=?
                WHERE id=?
                """,
                (
                    float(water_done_l) if water_done_l is not None else float(row["water_done_l"]),
                    float(time_done_min) if time_done_min is not None else float(row["time_done_min"]),
                    float(fert_done) if fert_done is not None else float(row["fert_done"]),
                    status if status is not None else row["status"],
                    started_at if started_at is not None else row["started_at"],
                    ended_at if ended_at is not None else row["ended_at"],
                    item_id,
                ),
            )

    def finish_active_runs(self, status: str = "stopped") -> None:
        now = utcnow_iso()
        with self._lock, self._conn:
            active_ids = [
                int(r["id"])
                for r in self._conn.execute("SELECT id FROM irrigation_runs WHERE status='running'").fetchall()
            ]
            for rid in active_ids:
                if status == "completed":
                    self._conn.execute(
                        """
                        UPDATE run_zone_items
                        SET status='done',
                            water_done_l=CASE WHEN water_target_l > 0 THEN water_target_l ELSE water_done_l END,
                            time_done_min=CASE WHEN time_target_min > 0 THEN time_target_min ELSE time_done_min END,
                            fert_done=CASE WHEN fert_target > 0 THEN fert_target ELSE fert_done END,
                            ended_at=COALESCE(ended_at, ?)
                        WHERE run_id=? AND status IN ('queued','in_progress')
                        """,
                        (now, rid),
                    )
                else:
                    self._conn.execute(
                        "UPDATE run_zone_items SET status='stopped', ended_at=COALESCE(ended_at, ?) WHERE run_id=? AND status IN ('queued','in_progress')",
                        (now, rid),
                    )
                self._conn.execute(
                    "UPDATE irrigation_runs SET status=?, ended_at=? WHERE id=?",
                    (status, now, rid),
                )

    # ---------- Water Ledger ----------

    def log_water(self, zone: int, litres: float, source: str = "meter", ts: str | None = None) -> None:
        if litres <= 0 or not (1 <= zone <= 6):
            return
        with self._lock, self._conn:
            self._conn.execute(
                "INSERT INTO water_log(ts, zone, litres, source) VALUES (?,?,?,?)",
                (ts or utcnow_iso(), zone, float(litres), source),
            )

    def water_today_per_zone(self) -> dict[int, float]:
        today = dt.datetime.now(dt.timezone.utc).date().isoformat()
        with self._lock:
            rows = self._conn.execute(
                "SELECT zone, ROUND(SUM(litres), 1) AS total_l FROM water_log WHERE ts >= ? GROUP BY zone",
                (today,),
            ).fetchall()
            return {int(r["zone"]): float(r["total_l"]) for r in rows}

    def water_analytics(
        self, days: int, allowed_zones: list[int], zone_filter: int | list[int] | None = None
    ) -> dict[str, Any]:
        cutoff = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=days)).isoformat(timespec="seconds")
        if isinstance(zone_filter, list):
            req_set = set(zone_filter)
            zones = [z for z in allowed_zones if z in req_set]
        else:
            zones = [z for z in allowed_zones if zone_filter is None or z == zone_filter]
        if not zones:
            return {"days": [], "per_zone_totals": {}, "total_litres": 0.0}
        placeholders = ",".join("?" * len(zones))
        with self._lock:
            rows = self._conn.execute(
                f"""
                SELECT substr(ts, 1, 10) AS day, zone, ROUND(SUM(litres), 1) AS total_l
                FROM water_log
                WHERE ts >= ? AND zone IN ({placeholders})
                GROUP BY day, zone
                ORDER BY day, zone
                """,
                [cutoff, *zones],
            ).fetchall()

        by_day: dict[str, dict[int, float]] = {}
        per_zone: dict[int, float] = {z: 0.0 for z in zones}
        total = 0.0
        for r in rows:
            day = r["day"]
            z = int(r["zone"])
            val = float(r["total_l"])
            by_day.setdefault(day, {})[z] = val
            per_zone[z] = round(per_zone.get(z, 0.0) + val, 1)
            total += val

        day_list = []
        for day in sorted(by_day):
            entry = {"day": day, "total_litres": round(sum(by_day[day].values()), 1), "zones": {}}
            for z in zones:
                entry["zones"][str(z)] = round(by_day[day].get(z, 0.0), 1)
            day_list.append(entry)

        return {
            "days": day_list,
            "per_zone_totals": {str(z): per_zone[z] for z in zones},
            "total_litres": round(total, 1),
        }

    # ---------- Fertigation Ledger ----------

    def log_fertigation(
        self,
        *,
        zones: list[int],
        subzones: list[str] | None = None,
        fertiliser_type: str,
        target_kg: float,
        actual_kg: float | None,
        water_litres: float,
        triggered_by: str,
        source: str = "app",
        status: str = "started",
        notes: str = "",
        unit: str = "kg",
        ts: str | None = None,
    ) -> dict[str, Any]:
        clean_zones = sorted({int(z) for z in zones if 1 <= int(z) <= 6})
        clean_subzones = [str(s).strip().lower() for s in (subzones or []) if str(s).strip()]
        if not clean_subzones:
            clean_subzones = [str(z) for z in clean_zones]
        clean_unit = "L" if str(unit).upper() == "L" else "kg"
        with self._lock, self._conn:
            cur = self._conn.execute(
                """
                INSERT INTO fertigation_log(ts, zones, subzones, fertiliser_type, target_kg, actual_kg, unit, water_litres, triggered_by, source, status, notes)
                VALUES (?,?,?,?,?,?,?,?,?,?,?,?)
                """,
                (
                    ts or utcnow_iso(),
                    json.dumps(clean_zones),
                    json.dumps(clean_subzones),
                    fertiliser_type.strip(),
                    float(target_kg),
                    float(actual_kg) if actual_kg is not None else None,
                    clean_unit,
                    float(water_litres),
                    triggered_by,
                    source,
                    status,
                    notes.strip(),
                ),
            )
            fid = int(cur.lastrowid)
            row = self._conn.execute("SELECT * FROM fertigation_log WHERE id=?", (fid,)).fetchone()
        return self._row_to_fert(row)

    def complete_fertigation(self, fert_log_id: int, actual_kg: float, status: str = "completed") -> None:
        with self._lock, self._conn:
            self._conn.execute(
                "UPDATE fertigation_log SET actual_kg=?, status=? WHERE id=?",
                (float(actual_kg), status, fert_log_id),
            )

    def _row_to_fert(self, r: sqlite3.Row) -> dict[str, Any]:
        d = dict(r)
        d["zones"] = json.loads(d["zones"])
        raw_sub = d.get("subzones")
        try:
            d["subzones"] = json.loads(raw_sub) if raw_sub else []
        except (TypeError, ValueError):
            d["subzones"] = []
        if not d["subzones"]:
            d["subzones"] = [str(z) for z in d["zones"]]
        if "unit" not in d or not d["unit"]:
            d["unit"] = "kg"
        return d

    def latest_fertigation_per_zone(self) -> dict[int, dict[str, Any]]:
        with self._lock:
            rows = self._conn.execute("SELECT * FROM fertigation_log ORDER BY ts DESC LIMIT 100").fetchall()
        out: dict[int, dict[str, Any]] = {}
        for r in rows:
            rec = self._row_to_fert(r)
            for z in rec["zones"]:
                if z not in out:
                    out[z] = rec
            if len(out) == 6:
                break
        return out

    def fertigation_analytics(
        self, days: int, allowed_zones: list[int], zone_filter: int | list[int] | None = None
    ) -> dict[str, Any]:
        cutoff = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=days)).isoformat(timespec="seconds")
        if isinstance(zone_filter, list):
            req_set = set(zone_filter)
            target_zones = {z for z in allowed_zones if z in req_set}
        else:
            target_zones = {z for z in allowed_zones if zone_filter is None or z == zone_filter}
        with self._lock:
            rows = self._conn.execute(
                "SELECT * FROM fertigation_log WHERE ts >= ? ORDER BY ts DESC LIMIT 500",
                (cutoff,),
            ).fetchall()

        records: list[dict[str, Any]] = []
        by_type: dict[str, float] = {}
        by_zone: dict[int, float] = {z: 0.0 for z in sorted(target_zones)}
        by_day_type: dict[str, dict[str, float]] = {}

        for r in rows:
            rec = self._row_to_fert(r)
            rec_zones = [z for z in rec["zones"] if z in target_zones]
            if not rec_zones:
                continue
            kg_total = rec["actual_kg"] if rec["actual_kg"] is not None else rec["target_kg"]
            share_ratio = len(rec_zones) / max(len(rec["zones"]), 1)
            kg_visible = round(kg_total * share_ratio, 3)

            rec_out = dict(rec)
            rec_out["zones"] = rec_zones
            rec_out["subzones"] = [
                sz for sz in (rec.get("subzones") or [])
                if sz and sz[0].isdigit() and int(sz[0]) in target_zones
            ] or [str(z) for z in rec_zones]
            rec_out["effective_kg"] = kg_visible
            records.append(rec_out)

            ft = rec["fertiliser_type"]
            by_type[ft] = round(by_type.get(ft, 0.0) + kg_visible, 2)
            per_z = kg_total / max(len(rec["zones"]), 1)
            for z in rec_zones:
                by_zone[z] = round(by_zone.get(z, 0.0) + per_z, 2)
            day = rec["ts"][:10]
            by_day_type.setdefault(day, {})
            by_day_type[day][ft] = round(by_day_type[day].get(ft, 0.0) + kg_visible, 2)

        return {
            "total_kg": round(sum(by_type.values()), 2),
            "by_type": by_type,
            "by_zone": {str(k): v for k, v in by_zone.items()},
            "by_day": [{"day": d, "types": by_day_type[d]} for d in sorted(by_day_type)],
            "records": records,
        }

    # ---------- Soil Ledger ----------

    def log_soil(
        self,
        *,
        zone: int,
        source: str,
        moisture_pct: float | None = None,
        temp_c: float | None = None,
        ec_ds_m: float | None = None,
        pore_ec_ds_m: float | None = None,
        logged_by: str = "system",
        ts: str | None = None,
    ) -> dict[str, Any]:
        with self._lock, self._conn:
            cur = self._conn.execute(
                """
                INSERT INTO soil_log(ts, zone, source, moisture_pct, temp_c, ec_ds_m, pore_ec_ds_m, logged_by)
                VALUES (?,?,?,?,?,?,?,?)
                """,
                (
                    ts or utcnow_iso(),
                    int(zone),
                    source,
                    moisture_pct,
                    temp_c,
                    ec_ds_m,
                    pore_ec_ds_m,
                    logged_by,
                ),
            )
            sid = int(cur.lastrowid)
            row = self._conn.execute("SELECT * FROM soil_log WHERE id=?", (sid,)).fetchone()
            return dict(row)

    def latest_soil_per_zone(self) -> dict[int, dict[str, Any]]:
        """Most recent soil reading per zone (0..6) with age_hours computed from UTC now."""
        now = dt.datetime.now(dt.timezone.utc)
        with self._lock:
            rows = self._conn.execute(
                """
                SELECT s.*
                FROM soil_log s
                INNER JOIN (
                    SELECT zone, MAX(id) AS max_id
                    FROM soil_log
                    WHERE moisture_pct IS NOT NULL
                    GROUP BY zone
                ) latest ON s.id = latest.max_id
                """
            ).fetchall()
        out: dict[int, dict[str, Any]] = {}
        for r in rows:
            item = dict(r)
            parsed = parse_iso(item["ts"])
            item["age_hours"] = round((now - parsed).total_seconds() / 3600.0, 2) if parsed else 9999.0
            out[int(item["zone"])] = item
        return out

    def soil_analytics(
        self, days: int, allowed_zones: list[int], zone_filter: int | list[int] | None = None
    ) -> dict[str, Any]:
        cutoff = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=days)).isoformat(timespec="seconds")
        if isinstance(zone_filter, list):
            req_set = set(zone_filter)
            zones = [z for z in allowed_zones if z in req_set]
            include_ms01 = len(zones) == len(allowed_zones) and len(allowed_zones) == 6
        else:
            zones = [z for z in allowed_zones if zone_filter is None or z == zone_filter]
            include_ms01 = zone_filter is None and len(allowed_zones) == 6
        if include_ms01:
            zones_query = [0, *zones]
        else:
            zones_query = list(zones)
        if not zones_query:
            return {"latest_per_zone": {}, "series": []}

        placeholders = ",".join("?" * len(zones_query))
        with self._lock:
            rows = self._conn.execute(
                f"""
                SELECT * FROM soil_log
                WHERE ts >= ? AND zone IN ({placeholders})
                ORDER BY ts ASC
                LIMIT 1000
                """,
                [cutoff, *zones_query],
            ).fetchall()

        series = [dict(r) for r in rows]
        latest: dict[str, dict[str, Any]] = {}
        for item in series:
            latest[str(item["zone"])] = item

        return {"latest_per_zone": latest, "series": series}

    # ---------- Audit Log ----------

    def log_audit(self, username: str, role: str, action: str, details: str = "") -> None:
        with self._lock, self._conn:
            self._conn.execute(
                "INSERT INTO audit_log(ts, username, role, action, details) VALUES (?,?,?,?,?)",
                (utcnow_iso(), username, role, action, details),
            )

    def list_audit(self, limit: int = 100) -> list[dict[str, Any]]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT * FROM audit_log ORDER BY id DESC LIMIT ?", (limit,)
            ).fetchall()
            return [dict(r) for r in rows]

    # ---------- Crop Fertigation Schedules & Zone/Subzone Plantings ----------

    def list_crop_schedules(self) -> list[dict[str, Any]]:
        with self._lock:
            scheds = self._conn.execute("SELECT * FROM crop_schedules ORDER BY id").fetchall()
            out = []
            for s in scheds:
                d = dict(s)
                steps = self._conn.execute(
                    "SELECT * FROM crop_schedule_steps WHERE schedule_id=? ORDER BY day_from, sort_order, id",
                    (s["id"],),
                ).fetchall()
                d["steps"] = [dict(st) for st in steps]
                out.append(d)
            return out

    def get_crop_schedule(self, schedule_id: int) -> dict[str, Any] | None:
        with self._lock:
            s = self._conn.execute("SELECT * FROM crop_schedules WHERE id=?", (schedule_id,)).fetchone()
            if not s:
                return None
            d = dict(s)
            steps = self._conn.execute(
                "SELECT * FROM crop_schedule_steps WHERE schedule_id=? ORDER BY day_from, sort_order, id",
                (schedule_id,),
            ).fetchall()
            d["steps"] = [dict(st) for st in steps]
            return d

    def upsert_crop_schedule(
        self,
        *,
        name: str,
        description: str,
        steps: list[dict[str, Any]],
        schedule_id: int | None = None,
    ) -> dict[str, Any]:
        with self._lock, self._conn:
            if schedule_id is not None:
                existing = self._conn.execute("SELECT id FROM crop_schedules WHERE id=?", (schedule_id,)).fetchone()
                if not existing:
                    raise KeyError("Schedule not found")
                self._conn.execute(
                    "UPDATE crop_schedules SET name=?, description=? WHERE id=?",
                    (name.strip(), description.strip(), schedule_id),
                )
                self._conn.execute("DELETE FROM crop_schedule_steps WHERE schedule_id=?", (schedule_id,))
                sid = int(schedule_id)
            else:
                existing = self._conn.execute(
                    "SELECT id FROM crop_schedules WHERE name=?", (name.strip(),)
                ).fetchone()
                if existing:
                    sid = int(existing["id"])
                    self._conn.execute(
                        "UPDATE crop_schedules SET description=? WHERE id=?",
                        (description.strip(), sid),
                    )
                    self._conn.execute("DELETE FROM crop_schedule_steps WHERE schedule_id=?", (sid,))
                else:
                    cur = self._conn.execute(
                        "INSERT INTO crop_schedules(name, description, created_at) VALUES (?,?,?)",
                        (name.strip(), description.strip(), utcnow_iso()),
                    )
                    sid = int(cur.lastrowid)

            for idx, st in enumerate(steps):
                self._conn.execute(
                    """
                    INSERT INTO crop_schedule_steps(
                        schedule_id, stage_name, day_from, day_to, every_n_days,
                        fertiliser_type, dose_per_zone, unit, water_litres, notes, sort_order
                    ) VALUES (?,?,?,?,?,?,?,?,?,?,?)
                    """,
                    (
                        sid,
                        str(st["stage_name"]).strip(),
                        int(st["day_from"]),
                        int(st["day_to"]),
                        max(1, int(st.get("every_n_days", 4))),
                        str(st.get("fertiliser_type", "")).strip(),
                        float(st.get("dose_per_zone", 0.0)),
                        "L" if str(st.get("unit", "kg")).upper() == "L" else "kg",
                        float(st.get("water_litres", 2000.0)),
                        str(st.get("notes", "")).strip(),
                        idx * 10,
                    ),
                )
        res = self.get_crop_schedule(sid)
        assert res is not None
        return res

    def delete_crop_schedule(self, schedule_id: int) -> bool:
        with self._lock, self._conn:
            cur = self._conn.execute("DELETE FROM crop_schedules WHERE id=?", (schedule_id,))
            return cur.rowcount > 0

    def list_zone_plantings(self, allowed_zones: list[int] | None = None) -> list[dict[str, Any]]:
        allowed = set(allowed_zones) if allowed_zones is not None else set(ALL_ZONES)
        with self._lock:
            rows = self._conn.execute(
                """
                SELECT p.*, c.name AS crop_name
                FROM zone_plantings p
                JOIN crop_schedules c ON c.id = p.schedule_id
                WHERE p.active = 1
                ORDER BY p.zone, p.subzone
                """
            ).fetchall()
            return [dict(r) for r in rows if int(r["zone"]) in allowed]

    def set_zone_planting(
        self,
        *,
        zone: int,
        subzone: str,
        schedule_id: int,
        sow_date: str,
        variety: str = "",
        notes: str = "",
    ) -> dict[str, Any]:
        sub = subzone.lower() if subzone.lower() in ("both", "a", "b") else "both"
        sched = self.get_crop_schedule(schedule_id)
        if not sched:
            raise ValueError("Crop schedule not found")
        # Validate ISO date
        dt.date.fromisoformat(sow_date[:10])
        with self._lock, self._conn:
            # Deactivate conflicting active planting on the same zone/subzone
            if sub == "both":
                self._conn.execute("UPDATE zone_plantings SET active=0 WHERE zone=? AND active=1", (zone,))
            else:
                self._conn.execute(
                    "UPDATE zone_plantings SET active=0 WHERE zone=? AND subzone IN ('both', ?) AND active=1",
                    (zone, sub),
                )
            cur = self._conn.execute(
                """
                INSERT INTO zone_plantings(zone, subzone, schedule_id, sow_date, variety, notes, active, created_at)
                VALUES (?,?,?,?,?,?,1,?)
                """,
                (zone, sub, schedule_id, sow_date[:10], variety.strip(), notes.strip(), utcnow_iso()),
            )
            pid = int(cur.lastrowid)
            # Sync exact per-subzone crop label on zone_config without overwriting the sibling half!
            crop_short = sched["name"].split("—")[0].strip()
            if variety.strip():
                crop_short = f"{crop_short} ({variety.strip()})"
            crop_short = crop_short[:60]
            zc = self._conn.execute("SELECT crop_a, crop_b FROM zone_config WHERE zone=?", (zone,)).fetchone()
            cur_a = zc["crop_a"] if zc else ""
            cur_b = zc["crop_b"] if zc else ""
            if sub == "both":
                new_a, new_b = crop_short, crop_short
            elif sub == "a":
                new_a, new_b = crop_short, cur_b
            else:
                new_a, new_b = cur_a, crop_short
            self._conn.execute(
                "UPDATE zone_config SET crop=?, crop_a=?, crop_b=? WHERE zone=?",
                (self._compose_zone_crop(new_a, new_b), new_a, new_b, zone),
            )
            row = self._conn.execute(
                "SELECT p.*, c.name AS crop_name FROM zone_plantings p JOIN crop_schedules c ON c.id=p.schedule_id WHERE p.id=?",
                (pid,),
            ).fetchone()
            return dict(row)

    def set_crop_block_plantings(
        self,
        *,
        slots: list[str],
        schedule_id: int,
        sow_date: str,
        variety: str = "",
        notes: str = "",
    ) -> list[dict[str, Any]]:
        """Tag a multi-subzone block (e.g. ['1a', '1b', '2a'] = ~1.5 acres) in one action.

        Automatically merges a+b of the same zone into 'both' while keeping single halves ('a'/'b') split.
        """
        by_zone: dict[int, set[str]] = {}
        for raw in slots:
            s = str(raw).strip().lower()
            if len(s) == 1 and s.isdigit() and 1 <= int(s) <= 6:
                by_zone.setdefault(int(s), set()).update({"a", "b"})
            elif len(s) == 2 and s[0].isdigit() and 1 <= int(s[0]) <= 6 and s[1] in ("a", "b"):
                by_zone.setdefault(int(s[0]), set()).add(s[1])
            else:
                raise ValueError(f"Invalid subzone slot: {raw}")
        if not by_zone:
            raise ValueError("Select at least one zone or subzone")
        created: list[dict[str, Any]] = []
        for z in sorted(by_zone):
            subs = by_zone[z]
            if subs == {"a", "b"}:
                created.append(
                    self.set_zone_planting(
                        zone=z, subzone="both", schedule_id=schedule_id,
                        sow_date=sow_date, variety=variety, notes=notes,
                    )
                )
            else:
                for sub in sorted(subs):
                    created.append(
                        self.set_zone_planting(
                            zone=z, subzone=sub, schedule_id=schedule_id,
                            sow_date=sow_date, variety=variety, notes=notes,
                        )
                    )
        return created

    def clear_zone_planting(self, planting_id: int) -> bool:
        with self._lock, self._conn:
            row = self._conn.execute("SELECT zone, subzone FROM zone_plantings WHERE id=? AND active=1", (planting_id,)).fetchone()
            cur = self._conn.execute("UPDATE zone_plantings SET active=0 WHERE id=?", (planting_id,))
            if row:
                z, sub = int(row["zone"]), str(row["subzone"])
                zc = self._conn.execute("SELECT crop_a, crop_b FROM zone_config WHERE zone=?", (z,)).fetchone()
                if zc:
                    new_a = "" if sub in ("both", "a") else zc["crop_a"]
                    new_b = "" if sub in ("both", "b") else zc["crop_b"]
                    self._conn.execute(
                        "UPDATE zone_config SET crop=?, crop_a=?, crop_b=? WHERE zone=?",
                        (self._compose_zone_crop(new_a, new_b), new_a, new_b, z),
                    )
            return cur.rowcount > 0

    def crop_suggestions(self, allowed_zones: list[int], today: dt.date | None = None) -> dict[str, Any]:
        plantings = self.list_zone_plantings(allowed_zones)
        schedules_by_id = {s["id"]: s for s in self.list_crop_schedules()}
        with self._lock:
            rows = self._conn.execute(
                "SELECT * FROM fertigation_log ORDER BY ts DESC LIMIT 250"
            ).fetchall()
        logs = [self._row_to_fert(r) for r in rows]
        return compute_crop_suggestions(
            plantings=plantings,
            schedules_by_id=schedules_by_id,
            recent_fert_logs=logs,
            today=today,
        )

    # ---------- Demo Seed (only if empty & demo_mode) ----------

    def seed_demo_data_if_empty(self) -> None:
        with self._lock:
            has_water = self._conn.execute("SELECT COUNT(*) FROM water_log").fetchone()[0] > 0
            if has_water:
                return
        now = dt.datetime.now(dt.timezone.utc)
        # Seed varied per-zone soil humidity so the Farm Map gradient looks vivid immediately!
        # Note: Zone 5 has an older reading (> 48h) so it demonstrates Farm Average fallback!
        demo_latest_soil = {
            1: (19.5, 23.4, 0.82, 4),   # Dry (amber/orange), S2108 4h ago
            2: (33.8, 22.1, 0.94, 6),   # Optimal (green), S2108 6h ago
            3: (27.4, 22.6, 0.88, 12),  # Slightly dry-optimal, S2108 12h ago
            4: (42.5, 21.5, 1.08, 3),   # Moist optimal, S2108 3h ago
            5: (31.0, 21.9, 0.91, 72),  # Stale (72h > 48h) -> falls back to farm average!
            6: (53.2, 20.8, 1.15, 2),   # Wet (deep teal-blue), S2108 2h ago
        }
        fert_schedule = [
            (8, [1, 2], "NPK 19-19-19", 4.0, 3.95, 6000, "admin", "app", "kg", "Baseline vegetative feed"),
            (6, [3, 4], "MAP 12-61-0", 3.0, 3.05, 5500, "caretaker", "tough", "kg", "Pump-room Tough trigger"),
            (4, [5, 6], "Calcium Nitrate", 3.5, 3.45, 5800, "controller", "app", "kg", "Afternoon dose"),
            (2, [1, 3, 5], "SOP 0-0-50", 4.5, 4.48, 7500, "caretaker", "tough", "kg", "Potash round"),
            (1, [2, 4, 6], "Micronutrients", 1.5, 1.52, 6000, "controller", "app", "L", "Trace liquid mix"),
        ]
        for day_offset in range(9, 0, -1):
            day_ts = (now - dt.timedelta(days=day_offset)).replace(hour=6, minute=30, second=0)
            for z in ALL_ZONES:
                litres = 1800 + (z * 180) + ((day_offset * 130) % 450)
                self.log_water(z, float(litres), source="meter", ts=day_ts.isoformat(timespec="seconds"))
                moisture = round(29.0 + (z * 1.4) + ((day_offset % 3) * 1.8), 1)
                temp = round(21.2 + (z * 0.35) + (day_offset % 4) * 0.4, 2)
                ec = round(0.75 + (z * 0.08) + ((day_offset % 3) * 0.05), 2)
                if not (z == 5 and day_offset < 3):
                    self.log_soil(
                        zone=z,
                        source="s2108" if z > 1 else "ms01",
                        moisture_pct=moisture,
                        temp_c=temp,
                        ec_ds_m=ec,
                        pore_ec_ds_m=round(ec * 1.45, 2),
                        logged_by="demo",
                        ts=(day_ts + dt.timedelta(hours=2)).isoformat(timespec="seconds"),
                    )
        for z, (m, t, ec, age_h) in demo_latest_soil.items():
            ts = (now - dt.timedelta(hours=age_h)).isoformat(timespec="seconds")
            self.log_soil(
                zone=z,
                source="s2108",
                moisture_pct=m,
                temp_c=t,
                ec_ds_m=ec,
                pore_ec_ds_m=round(ec * 1.45, 2),
                logged_by="demo",
                ts=ts,
            )
        for day_offset, zones, ftype, tgt, act, water_l, who, src, unit, notes in fert_schedule:
            ts = (now - dt.timedelta(days=day_offset)).replace(hour=8, minute=15, second=0).isoformat(timespec="seconds")
            self.log_fertigation(
                zones=zones,
                fertiliser_type=ftype,
                target_kg=tgt,
                actual_kg=act,
                water_litres=water_l,
                triggered_by=who,
                source=src,
                status="completed",
                notes=notes,
                unit=unit,
                ts=ts,
            )
