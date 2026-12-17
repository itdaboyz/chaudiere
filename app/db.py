"""Stockage SQLite : journal, commandes, relevés de compteurs, réglages, abonnements push."""

from __future__ import annotations

import json
import sqlite3
import threading
import time
from pathlib import Path
from typing import Any

SCHEMA = """
CREATE TABLE IF NOT EXISTS journal (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts REAL NOT NULL,
    level TEXT NOT NULL,          -- info | warning | error
    kind TEXT NOT NULL,           -- command | planning | thermostat | connection | boiler | system
    message TEXT NOT NULL,
    details TEXT
);
CREATE INDEX IF NOT EXISTS journal_ts ON journal(ts);

CREATE TABLE IF NOT EXISTS commands (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts REAL NOT NULL,
    device TEXT NOT NULL,
    commands TEXT NOT NULL,       -- JSON [[name, params], ...]
    reason TEXT,
    exec_id TEXT,
    status TEXT NOT NULL,         -- simulated | sent | completed | failed | error
    done_ts REAL,
    error TEXT
);
CREATE INDEX IF NOT EXISTS commands_exec ON commands(exec_id);

CREATE TABLE IF NOT EXISTS readings (
    ts REAL NOT NULL,
    counter TEXT NOT NULL,        -- total | heating | dhw
    wh REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS readings_ts ON readings(counter, ts);

CREATE TABLE IF NOT EXISTS settings (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);

-- Météo horaire (Open-Meteo), pour l'adaptation au froid et le mode été.
CREATE TABLE IF NOT EXISTS weather (
    ts REAL PRIMARY KEY,          -- début de l'heure
    temp REAL NOT NULL
);

-- Consigne de chauffage réellement visée, relevée toutes les 15 min (NULL = chauffage coupé).
CREATE TABLE IF NOT EXISTS targets (
    ts REAL NOT NULL,
    target REAL,
    kind TEXT NOT NULL            -- planning | manual | thermostat | absence | summer
);
CREATE INDEX IF NOT EXISTS targets_ts ON targets(ts);

-- API Magellan : températures de l'eau de chauffage (ts = date de mise à jour côté Atlantic).
CREATE TABLE IF NOT EXISTS water (
    ts REAL PRIMARY KEY,
    flow REAL,                    -- départ (°C)
    ret REAL,                     -- retour (°C)
    flow_request REAL             -- consigne de départ demandée (°C)
);

-- API Magellan : compteurs de démarrages du brûleur (starts_heating | starts_dhw).
CREATE TABLE IF NOT EXISTS burner (
    ts REAL NOT NULL,
    kind TEXT NOT NULL,
    starts REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS burner_ts ON burner(kind, ts);

-- Température de la pièce (sonde d'ambiance), relevée toutes les 15 min : inertie de la maison.
CREATE TABLE IF NOT EXISTS room (
    ts REAL PRIMARY KEY,
    temp REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS push_subscriptions (
    endpoint TEXT PRIMARY KEY,
    data TEXT NOT NULL,
    user TEXT,
    ts REAL NOT NULL
);
"""


class DB:
    def __init__(self, path: Path):
        path.parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(path, check_same_thread=False, isolation_level=None)
        self._conn.row_factory = sqlite3.Row
        self._conn.execute("PRAGMA journal_mode=WAL")
        self._lock = threading.Lock()
        with self._lock:
            self._conn.executescript(SCHEMA)

    def execute(self, sql: str, params: tuple = ()) -> sqlite3.Cursor:
        with self._lock:
            return self._conn.execute(sql, params)

    def query(self, sql: str, params: tuple = ()) -> list[dict[str, Any]]:
        with self._lock:
            return [dict(r) for r in self._conn.execute(sql, params).fetchall()]

    # --- journal -----------------------------------------------------------
    def log(self, level: str, kind: str, message: str, details: Any = None) -> int:
        cur = self.execute(
            "INSERT INTO journal(ts, level, kind, message, details) VALUES (?,?,?,?,?)",
            (time.time(), level, kind, message, json.dumps(details, default=str) if details is not None else None),
        )
        return int(cur.lastrowid)

    def journal(self, limit: int = 200, kind: str | None = None, level: str | None = None) -> list[dict]:
        sql, params = "SELECT * FROM journal", []
        where = []
        if kind:
            where.append("kind = ?")
            params.append(kind)
        if level:
            where.append("level = ?")
            params.append(level)
        if where:
            sql += " WHERE " + " AND ".join(where)
        sql += " ORDER BY ts DESC LIMIT ?"
        params.append(limit)
        rows = self.query(sql, tuple(params))
        for r in rows:
            r["details"] = json.loads(r["details"]) if r["details"] else None
        return rows

    # --- réglages ----------------------------------------------------------
    def get_setting(self, key: str, default: Any = None) -> Any:
        rows = self.query("SELECT value FROM settings WHERE key = ?", (key,))
        return json.loads(rows[0]["value"]) if rows else default

    def set_setting(self, key: str, value: Any) -> None:
        self.execute(
            "INSERT INTO settings(key, value) VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value = excluded.value",
            (key, json.dumps(value)),
        )

    # --- relevés -----------------------------------------------------------
    def add_reading(self, counter: str, wh: float, ts: float | None = None) -> None:
        self.execute("INSERT INTO readings(ts, counter, wh) VALUES (?,?,?)", (ts or time.time(), counter, wh))

    def last_reading(self, counter: str) -> dict | None:
        rows = self.query("SELECT * FROM readings WHERE counter = ? ORDER BY ts DESC LIMIT 1", (counter,))
        return rows[0] if rows else None
