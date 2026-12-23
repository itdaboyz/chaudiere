"""Lecture seule de l'API Atlantic « Magellan » (celle de l'appli Cozytouch actuelle).

Overkiz ne donne ni la température de l'eau de chauffage ni les compteurs du brûleur ;
Magellan les donne pour la même chaudière. Aucune écriture n'est faite ici : on lit
l'installation (setupviewv2) toutes les 5 minutes et la table des codes défaut du modèle.
Accès repris de l'intégration Home Assistant gduteil/cozytouch.
"""

from __future__ import annotations

import asyncio
import json
import logging
import time
from pathlib import Path
from typing import Any

import httpx

from .db import DB

log = logging.getLogger(__name__)

API = "https://apis.groupe-atlantic.com"
# Identifiant client public de l'appli Cozytouch (le même que pyoverkiz).
CLIENT = "Q3RfMUpWeVRtSUxYOEllZkE3YVVOQmpGblpVYToyRWNORHpfZHkzNDJVSnFvMlo3cFNKTnZVdjBh"
POLL = 300

# Identifiants de capacités (catalogue Atlantic /magellan/productmodels/capabilities).
CAPS = {
    "flow": 109,             # GENERATOR_WaterOut1 : départ eau chaudière (°C)
    "flow2": 110,            # GENERATOR_WaterOut2 : « départ zone 2 » ; à 1 zone, se comporte comme le corps de chauffe
                             # (reste chaud quand le circuit radiateurs refroidit, pompe à l'arrêt)
    "return": 116,           # GENRATOR_WaterReturn : retour eau (°C)
    "flow_request": 19,      # TESC1_NrjFlowSetpointRequest : consigne de départ demandée (°C)
    "control_setpoint": 17,  # ROOM1_ControlSetpoint : consigne d'ambiance réellement appliquée (°C)
    "room": 117,             # ROOM1_AmbientRoom (°C)
    "starts_heating": 89,    # GENERATOR_HeatingSuccessfulBurnerStarts
    "starts_dhw": 90,        # GENERATOR_DHWBurnerStarts
    "flame_too_low": 92,     # GENERATOR_HoursFlameTooLow (nombre de signaux de flamme trop faible)
    "pressure": 100,         # GENERATOR_WaterCircuitHeating (bar) : peu fiable, affichée seulement si plausible
    "error": 6,              # GENERATOR_Errors
    "rssi_pct": 169,         # RSSIPercentageQuality
}


def _num(v: Any) -> float | None:
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def parse_device(setup: Any) -> dict | None:
    """Extrait la chaudière d'une réponse setupviewv2 : {nom: (valeur, date de modification)}."""
    if not isinstance(setup, list) or not setup:
        return None
    devices = setup[0].get("devices") or []
    dev = next((d for d in devices if d.get("modelFamily") == "Boiler"), None) or next(
        (d for d in devices if any(c.get("capabilityId") == CAPS["flow"] for c in d.get("capabilities") or [])), None)
    if dev is None:
        return None
    caps = {c.get("capabilityId"): c for c in dev.get("capabilities") or []}
    values = {}
    for name, cid in CAPS.items():
        c = caps.get(cid)
        if c is not None:
            values[name] = (_num(c.get("value")), c.get("modificationDate"))
    return {"model_id": dev.get("modelId"), "name": dev.get("name"), "values": values,
            "raw": {str(k): v.get("value") for k, v in caps.items()}}


def parse_address(setup: Any) -> dict | None:
    try:
        a = setup[0]["address"]
        return {"lat": round(float(a["latitude"]), 2), "lon": round(float(a["longitude"]), 2), "city": a.get("locality")}
    except (TypeError, KeyError, IndexError, ValueError):
        return None


def starts_rate(rows: list[dict], now: float, window: float = 86400, min_span: float = 3 * 3600) -> dict | None:
    """Démarrages du brûleur en chauffage par heure, sur la fenêtre (24 h par défaut).

    rows : relevés (ts = date de modification Atlantic du compteur, starts) triés par ts.
    Le compteur n'est pas remonté en continu : on compare la plus ancienne valeur de la
    fenêtre (ou la dernière juste avant) à la plus récente. Rien sous 3 h d'écart.
    """
    pts = [(r["ts"], r["starts"]) for r in rows if r["starts"] is not None]
    if len(pts) < 2:
        return None
    last = pts[-1]
    before = [p for p in pts if p[0] <= now - window]
    first = before[-1] if before else pts[0]
    span = last[0] - first[0]
    if span < min_span or last[1] < first[1]:
        return None
    per_h = (last[1] - first[1]) / (span / 3600)
    return {"per_hour": round(per_h, 1), "per_day": round(per_h * 24), "hours": round(span / 3600, 1),
            "starts": int(last[1] - first[1])}


class Magellan:
    def __init__(self, user: str, password: str, db: DB, notifier, fake_file: Path | None = None):
        self.user, self.password = user, password
        self.db, self.notifier = db, notifier
        self.fake_file = fake_file
        self.token: str | None = None
        self.token_exp = 0.0
        self.data: dict | None = None
        self.address: dict | None = None  # position de l'installation (lat, lon, ville), pour la météo
        self.last_ok: float | None = None
        self.error: str | None = None
        self.faults: dict[int, list] = {}
        self._task: asyncio.Task | None = None
        self._backoff_until = 0.0

    # ---------------------------------------------------------------- boucle
    def start(self) -> None:
        self._task = asyncio.get_running_loop().create_task(self._loop())

    async def stop(self) -> None:
        if self._task:
            self._task.cancel()

    async def _loop(self) -> None:
        await asyncio.sleep(5)
        async with httpx.AsyncClient(timeout=30) as http:
            while True:
                try:
                    if time.time() >= self._backoff_until:
                        await self.poll(http)
                except asyncio.CancelledError:
                    return
                except Exception as exc:  # noqa: BLE001
                    log.warning("magellan: %s", exc)
                    if self.error is None:
                        self.db.log("warning", "connection", "Lecture Magellan impossible (température de l'eau)",
                                    {"erreur": str(exc)})
                    self.error = str(exc)
                    self.token = None
                try:
                    await asyncio.sleep(POLL)
                except asyncio.CancelledError:
                    return

    async def _get(self, http: httpx.AsyncClient, path: str) -> Any:
        if self.token is None or time.time() > self.token_exp:
            r = await http.post(API + "/users/token", data={
                "grant_type": "password", "scope": "openid",
                "username": "GA-PRIVATEPERSON/" + self.user, "password": self.password,
            }, headers={"Authorization": f"Basic {CLIENT}"})
            tok = r.json()
            if "access_token" not in tok:
                raise RuntimeError(f"connexion refusée ({tok.get('error') or r.status_code})")
            self.token = tok["access_token"]
            self.token_exp = time.time() + float(tok.get("expires_in", 3600)) - 60
        r = await http.get(API + path, headers={"Authorization": f"Bearer {self.token}"})
        if r.status_code == 429:
            self._backoff_until = time.time() + float(r.headers.get("Retry-After") or 900)
            raise RuntimeError("trop de requêtes (429), pause")
        if r.status_code == 401:
            self.token = None
        r.raise_for_status()
        return r.json()

    async def poll(self, http: httpx.AsyncClient | None = None) -> None:
        if self.fake_file is not None:
            setup = self._fake_setup()
        else:
            setup = await self._get(http, "/magellan/cozytouch/setupviewv2")
        dev = parse_device(setup)
        self.address = parse_address(setup)
        if dev is None:
            raise RuntimeError("aucune chaudière dans l'installation Magellan")
        if self.error is not None:
            self.db.log("info", "connection", "Lecture Magellan rétablie")
        self.error = None
        self.data = dev
        self.last_ok = time.time()
        if self.fake_file is None and dev.get("model_id") is not None and dev["model_id"] not in self.faults:
            try:
                table = await self._get(http, f"/magellan/productmodels/models/{dev['model_id']}/detailederrors")
                self.faults[dev["model_id"]] = table if isinstance(table, list) else []
            except Exception:  # noqa: BLE001
                self.faults[dev["model_id"]] = []
        self.record(dev)
        self.check_short_cycles()

    def _fake_setup(self) -> Any:
        """Développement : réponse d'exemple, horodatée maintenant, compteurs qui avancent (~4 démarrages/h)."""
        setup = json.loads(self.fake_file.read_text())
        now = time.time()
        for c in setup[0]["devices"][0]["capabilities"]:
            c["modificationDate"] = now - 60
            if c["capabilityId"] in (CAPS["starts_heating"], CAPS["starts_dhw"]):
                c["value"] = str(int(float(c["value"]) + now // 900))
        return setup

    # ---------------------------------------------------------------- relevés
    def record(self, dev: dict) -> None:
        v = dev["values"]
        flow, ts = v.get("flow", (None, None))
        if ts is not None and flow is not None:
            last = self.db.query("SELECT ts FROM water ORDER BY ts DESC LIMIT 1")
            if not last or last[0]["ts"] < ts:
                self.db.execute("INSERT INTO water(ts, flow, ret, flow_request) VALUES (?,?,?,?)",
                                (ts, flow, v.get("return", (None,))[0], v.get("flow_request", (None,))[0]))
        for name in ("starts_heating", "starts_dhw"):
            n, ts = v.get(name, (None, None))
            if n is None or ts is None:
                continue
            last = self.db.query("SELECT ts FROM burner WHERE kind = ? ORDER BY ts DESC LIMIT 1", (name,))
            if not last or last[0]["ts"] < ts:
                self.db.execute("INSERT INTO burner(ts, kind, starts) VALUES (?,?,?)", (ts, name, n))

    def rate(self, kind: str = "starts_heating") -> dict | None:
        now = time.time()
        rows = self.db.query("SELECT ts, starts FROM burner WHERE kind = ? AND ts > ? ORDER BY ts",
                             (kind, now - 7 * 86400))
        return starts_rate(rows, now)

    def check_short_cycles(self) -> None:
        r = self.rate()
        limit = float(self.db.get_setting("short_cycle_per_hour", 6))
        if r is None or r["per_hour"] <= limit:
            return
        last = self.db.get_setting("short_cycle_alert_ts", 0) or 0
        if time.time() - last < 86400:
            return
        self.db.set_setting("short_cycle_alert_ts", time.time())
        msg = (f"Cycles courts : {num(r['per_hour'])} démarrages du brûleur par heure en moyenne sur "
               f"{num(r['hours'], 0)} h (seuil {num(limit)})")
        self.db.log("warning", "boiler", msg, r)
        self.notifier.send("short_cycle", "Cycles courts du brûleur",
                           f"{num(r['per_hour'])} démarrages/h en moyenne. Voir Diagnostic.", "/#/diagnostic")

    def fresh(self, max_age: float = 3 * POLL) -> bool:
        return self.last_ok is not None and time.time() - self.last_ok < max_age

    def fault_label(self, code: Any) -> str | None:
        """Libellé Atlantic d'un code défaut, si la table du modèle en donne un."""
        if self.data is None:
            return None
        table = self.faults.get(self.data.get("model_id")) or []
        try:
            n = int(float(code))
        except (TypeError, ValueError):
            return None
        for e in table:
            if isinstance(e, dict) and e.get("parentProductErrorCode") == n and e.get("childProductErrorCode") is None:
                return (e.get("parentErrorLabel") or "").strip() or None
        return None

    # ---------------------------------------------------------------- état
    def status(self) -> dict:
        if self.data is None:
            return {"available": False, "error": self.error}
        v = self.data["values"]
        val = lambda k: v.get(k, (None, None))[0]  # noqa: E731
        ts = lambda k: v.get(k, (None, None))[1]  # noqa: E731
        p = val("pressure")
        flow, ret = val("flow"), val("return")
        return {
            "available": True, "error": self.error, "last_ok": self.last_ok,
            "flow": flow, "return": ret, "flow2": val("flow2"),
            "delta": round(flow - ret, 1) if flow is not None and ret is not None else None,
            "water_ts": ts("flow"),
            "flow_request": val("flow_request"), "control_setpoint": val("control_setpoint"),
            "starts_heating": val("starts_heating"), "starts_dhw": val("starts_dhw"),
            "flame_too_low": val("flame_too_low"),
            "pressure": p if p is not None and 0.3 <= p <= 4 else None,
            "rssi_pct": val("rssi_pct"),
            "rate_heating": self.rate("starts_heating"), "rate_dhw": self.rate("starts_dhw"),
        }


def num(x: float, digits: int = 1) -> str:
    return f"{x:.{digits}f}".replace(".", ",")
