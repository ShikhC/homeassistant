"""SQLite storage for users/roles, fertiliser catalog, water/fertigation/soil ledgers, and audit log."""
from __future__ import annotations

import datetime as dt
import json
import pathlib
import sqlite3
import threading
from typing import Any

ROLES = ("admin", "controller", "caretaker", "viewer")
ALL_ZONES = [1, 2, 3, 4, 5, 6]

DEFAULT_FERTILISERS = [
    ("NPK 19-19-19", "Balanced vegetative growth"),
    ("MAP 12-61-0", "Rooting & flowering (high phosphorus)"),
    ("SOP 0-0-50", "Fruiting & quality (potash)"),
    ("Calcium Nitrate", "Calcium & fast nitrogen"),
    ("Urea", "Nitrogen boost"),
    ("Micronutrients", "Chelated trace mix (Zn/Fe/B/Mn)"),
    ("Custom", "Specify fertiliser details in notes"),
]


def utcnow_iso() -> str:
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")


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
                    active INTEGER NOT NULL DEFAULT 1,
                    sort_order INTEGER NOT NULL DEFAULT 100
                );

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
                    fertiliser_type TEXT NOT NULL,
                    target_kg REAL NOT NULL,
                    actual_kg REAL,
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
                """
            )
            cur = self._conn.execute("SELECT COUNT(*) FROM fertiliser_types")
            if cur.fetchone()[0] == 0:
                for idx, (name, desc) in enumerate(DEFAULT_FERTILISERS, start=1):
                    self._conn.execute(
                        "INSERT INTO fertiliser_types(name, description, active, sort_order) VALUES (?,?,1,?)",
                        (name, desc, idx * 10),
                    )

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

    def list_fertilisers(self, include_inactive: bool = False) -> list[dict[str, Any]]:
        sql = "SELECT * FROM fertiliser_types"
        if not include_inactive:
            sql += " WHERE active = 1"
        sql += " ORDER BY sort_order, name"
        with self._lock:
            rows = self._conn.execute(sql).fetchall()
            return [
                {
                    "id": r["id"],
                    "name": r["name"],
                    "description": r["description"],
                    "active": bool(r["active"]),
                    "sort_order": r["sort_order"],
                }
                for r in rows
            ]

    def add_fertiliser(self, name: str, description: str = "") -> dict[str, Any]:
        with self._lock, self._conn:
            cur = self._conn.execute(
                "INSERT INTO fertiliser_types(name, description, active, sort_order) VALUES (?,?,1,100)",
                (name.strip(), description.strip()),
            )
            fid = int(cur.lastrowid)
            row = self._conn.execute("SELECT * FROM fertiliser_types WHERE id=?", (fid,)).fetchone()
            return {
                "id": row["id"],
                "name": row["name"],
                "description": row["description"],
                "active": bool(row["active"]),
                "sort_order": row["sort_order"],
            }

    def update_fertiliser(
        self, fert_id: int, *, name: str | None = None, description: str | None = None, active: bool | None = None
    ) -> dict[str, Any] | None:
        with self._lock, self._conn:
            row = self._conn.execute("SELECT * FROM fertiliser_types WHERE id=?", (fert_id,)).fetchone()
            if not row:
                return None
            self._conn.execute(
                "UPDATE fertiliser_types SET name=?, description=?, active=? WHERE id=?",
                (
                    name.strip() if name is not None else row["name"],
                    description.strip() if description is not None else row["description"],
                    1 if (active if active is not None else bool(row["active"])) else 0,
                    fert_id,
                ),
            )
            row = self._conn.execute("SELECT * FROM fertiliser_types WHERE id=?", (fert_id,)).fetchone()
            return {
                "id": row["id"],
                "name": row["name"],
                "description": row["description"],
                "active": bool(row["active"]),
                "sort_order": row["sort_order"],
            }

    # ---------- Water Ledger ----------

    def log_water(self, zone: int, litres: float, source: str = "meter", ts: str | None = None) -> None:
        if litres <= 0 or not (1 <= zone <= 6):
            return
        with self._lock, self._conn:
            self._conn.execute(
                "INSERT INTO water_log(ts, zone, litres, source) VALUES (?,?,?,?)",
                (ts or utcnow_iso(), zone, float(litres), source),
            )

    def water_analytics(self, days: int, allowed_zones: list[int], zone_filter: int | None = None) -> dict[str, Any]:
        cutoff = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=days)).isoformat(timespec="seconds")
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
        fertiliser_type: str,
        target_kg: float,
        actual_kg: float | None,
        water_litres: float,
        triggered_by: str,
        source: str = "app",
        status: str = "started",
        notes: str = "",
        ts: str | None = None,
    ) -> dict[str, Any]:
        clean_zones = sorted({int(z) for z in zones if 1 <= int(z) <= 6})
        with self._lock, self._conn:
            cur = self._conn.execute(
                """
                INSERT INTO fertigation_log(ts, zones, fertiliser_type, target_kg, actual_kg, water_litres, triggered_by, source, status, notes)
                VALUES (?,?,?,?,?,?,?,?,?,?)
                """,
                (
                    ts or utcnow_iso(),
                    json.dumps(clean_zones),
                    fertiliser_type.strip(),
                    float(target_kg),
                    float(actual_kg) if actual_kg is not None else None,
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
        return d

    def fertigation_analytics(
        self, days: int, allowed_zones: list[int], zone_filter: int | None = None
    ) -> dict[str, Any]:
        cutoff = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=days)).isoformat(timespec="seconds")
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
            # If user is zone-restricted (viewer), proportion kg across visible zones only.
            kg_total = rec["actual_kg"] if rec["actual_kg"] is not None else rec["target_kg"]
            share_ratio = len(rec_zones) / max(len(rec["zones"]), 1)
            kg_visible = round(kg_total * share_ratio, 3)

            rec_out = dict(rec)
            rec_out["zones"] = rec_zones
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

    def soil_analytics(
        self, days: int, allowed_zones: list[int], zone_filter: int | None = None
    ) -> dict[str, Any]:
        cutoff = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=days)).isoformat(timespec="seconds")
        # Zone 0 is the indicator-zone MS01 sensor; visible to staff (all zones) or if zone 1 is allowed.
        zones = [z for z in allowed_zones if zone_filter is None or z == zone_filter]
        if zone_filter is None and len(allowed_zones) == 6:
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

    # ---------- Demo Seed (only if empty & demo_mode) ----------

    def seed_demo_data_if_empty(self) -> None:
        with self._lock:
            has_water = self._conn.execute("SELECT COUNT(*) FROM water_log").fetchone()[0] > 0
            if has_water:
                return
        now = dt.datetime.now(dt.timezone.utc)
        # Seed 10 days of realistic farm water, fertigation, and soil readings so charts are immediately rich.
        fert_schedule = [
            (8, [1, 2], "NPK 19-19-19", 4.0, 3.95, 6000, "admin", "app", "Baseline vegetative feed"),
            (6, [3, 4], "MAP 12-61-0", 3.0, 3.05, 5500, "caretaker", "tough", "Pump-room Tough trigger"),
            (4, [5, 6], "Calcium Nitrate", 3.5, 3.45, 5800, "controller", "app", "Afternoon dose"),
            (2, [1, 3, 5], "SOP 0-0-50", 4.5, 4.48, 7500, "caretaker", "tough", "Potash round"),
            (1, [2, 4, 6], "Micronutrients", 1.5, 1.52, 6000, "controller", "app", "Trace mix"),
        ]
        for day_offset in range(9, -1, -1):
            day_ts = (now - dt.timedelta(days=day_offset)).replace(hour=6, minute=30, second=0)
            for z in ALL_ZONES:
                litres = 1800 + (z * 180) + ((day_offset * 130) % 450)
                self.log_water(z, float(litres), source="meter", ts=day_ts.isoformat(timespec="seconds"))
                moisture = round(29.0 + (z * 1.4) + ((day_offset % 3) * 1.8), 1)
                temp = round(21.2 + (z * 0.35) + (day_offset % 4) * 0.4, 2)
                ec = round(0.75 + (z * 0.08) + ((day_offset % 3) * 0.05), 2)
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
        for day_offset, zones, ftype, tgt, act, water_l, who, src, notes in fert_schedule:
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
                ts=ts,
            )
